"""One currency conversion per purchase. Reports use the original entry rate."""

import csv, io, re
from datetime import date, datetime, timezone
from decimal import Decimal, ROUND_HALF_UP
from html import escape
from typing import Literal
from uuid import UUID, uuid4
import httpx
from .gemini_settings import settings
from fastapi import HTTPException, Response
from pydantic import BaseModel, Field, ConfigDict, model_validator
from sqlalchemy import select
from .applications import database, router, Owner, owned, require_row
from ..database.models import Expense, TripPlan

base = "/{application_id}/expenses"


class Entry(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    day: date
    label: str = Field(min_length=1, max_length=70, pattern=r"^[^\x00-\x1f\x7f]+$")
    category: Literal["Stay", "Meals", "Transport", "Activities", "Other"]
    currency: Literal["INR", "AED", "SGD", "JPY", "THB"]
    amount: Decimal = Field(gt=0, le=100000000, max_digits=11, decimal_places=2)
    rate: Decimal = Field(gt=0, le=10000, max_digits=13, decimal_places=8)

    @model_validator(mode="after")
    def validate_price(self):
        if self.currency == "INR" and self.rate != 1:
            raise ValueError("INR rate must be one")
        if self.currency == "JPY" and self.amount != self.amount.to_integral_value():
            raise ValueError("Use whole yen")
        if self.paise() < 1 or self.paise() > 10000000000:
            raise ValueError("Amount outside range")
        return self

    def paise(self):
        return int(
            (self.amount * self.rate * 100).quantize(Decimal(1), rounding=ROUND_HALF_UP)
        )


def snapshot(db, t):
    plan = db.get(TripPlan, t.id)
    p = plan.payload if plan else {}
    matches = (p.get("destination"), p.get("arrival"), p.get("departure")) == (
        t.destination,
        str(t.arrival),
        str(t.departure),
    )
    budget = p["budget"] * 100 if matches else None
    rows = [
        dict(**r.payload, id=str(r.id))
        for r in db.scalars(
            select(Expense)
            .where(Expense.application_id == t.id)
            .order_by(Expense.updated_at.desc())
        )
    ]
    rows.sort(key=lambda r: r["day"], reverse=True)
    totals = {}
    for r in rows:
        totals[r["category"]] = totals.get(r["category"], 0) + r["paise"]
    return dict(
        destination=t.destination,
        budget=budget,
        spent=sum(totals.values()),
        totals=totals,
        rows=rows,
    )


@router.get(base)
def expenses(application_id: UUID, owner: Owner):
    with database() as db:
        return snapshot(db, require_row(db, owned(owner, application_id)))


def mutate(a, owner, data, e=None):
    with database() as db:
        t = require_row(db, owned(owner, a).with_for_update())
        if e is not None:
            row = db.scalar(
                select(Expense).where(Expense.id == e, Expense.application_id == a)
            )
            if not row:
                raise HTTPException(404, "Expense not found.")
        else:
            row = Expense(id=uuid4(), application_id=a)
        if data is None:
            db.delete(row)
        else:
            row.updated_at = datetime.now(timezone.utc)
            row.payload = dict(**data.model_dump(mode="json"), paise=data.paise())
            db.add(row)
        db.flush()
        result = snapshot(db, t)
        db.commit()
        return result


@router.post(base, status_code=201)
def create_expense(application_id: UUID, data: Entry, owner: Owner):
    return mutate(application_id, owner, data)


@router.put(base + "/{expense_id}")
def edit_expense(application_id: UUID, expense_id: UUID, data: Entry, owner: Owner):
    return mutate(application_id, owner, data, expense_id)


@router.delete(base + "/{expense_id}")
def delete_expense(application_id: UUID, expense_id: UUID, owner: Owner):
    return mutate(application_id, owner, None, expense_id)


@router.post(base + "/tips")
def tips(application_id: UUID, owner: Owner):
    data = expenses(application_id, owner)
    totals = data["totals"]
    if not totals:
        raise HTTPException(422, "Add an expense first.")
    top = max(totals, key=totals.get)
    share = round(100 * totals[top] / data["spent"])
    state = (
        "unbudgeted"
        if not data["budget"]
        else (
            "over"
            if data["spent"] > data["budget"]
            else "near" if data["spent"] >= data["budget"] * 0.8 else "within"
        )
    )
    local = {
        "Stay": "Compare the full cost of another night with transport from a cheaper area.",
        "Meals": "Set a daily food limit and compare lunch specials near your stops.",
        "Transport": "Group nearby stops and compare day passes with individual fares.",
        "Activities": "Check for free admission days before paying for another attraction.",
        "Other": "Review these purchases for optional extras before booking more.",
    }
    fallback = f"{top} accounts for {share}% of spending. " + local[top]
    try:
        key, model = settings()
        if not key or not re.fullmatch(r"[a-zA-Z0-9.-]+", model):
            raise ValueError()
        prompt = f"Give two short practical travel savings tips for {data['destination']}. Leading cost is {top}, {share}% of spending. Budget status is {state}. Avoid price claims, links or markdown."
        r = httpx.post(
            f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent",
            headers={"x-goog-api-key": key},
            json={"contents": [{"parts": [{"text": prompt}]}]},
            timeout=25,
        )
        r.raise_for_status()
        text = r.json()["candidates"][0]["content"]["parts"][0]["text"].strip()
        if not text:
            raise ValueError()
        return dict(source="Gemini", text=text[:1200])
    except (
        httpx.HTTPError,
        ValueError,
        KeyError,
        TypeError,
        IndexError,
        AttributeError,
        OSError,
    ):
        return dict(source="Local suggestion · Gemini unavailable", text=fallback)


def money(n):
    return f"{Decimal(n)/100:,.2f}"


def safe(s):
    return (
        "'" + s
        if s.lstrip().startswith(("=", "+", "-", "@", "＝", "＋", "－", "＠"))
        else s
    )


@router.get(base + "/report/{kind}")
def expense_report(application_id: UUID, kind: Literal["pdf", "csv"], owner: Owner):
    data = expenses(application_id, owner)
    rows = data["rows"]
    b = data["budget"]
    spent = data["spent"]
    headers = {
        "Cache-Control": "no-store",
        "Content-Disposition": f'attachment; filename="expenses.{kind}"',
    }
    if kind == "csv":
        buf = io.StringIO()
        writer = csv.writer(buf, quoting=csv.QUOTE_ALL)
        writer.writerow(
            [
                "Date",
                "Description",
                "Category",
                "Currency",
                "Original amount",
                "INR per unit",
                "INR amount",
            ]
        )
        for r in rows:
            writer.writerow(
                [
                    r["day"],
                    safe(r["label"]),
                    r["category"],
                    r["currency"],
                    r["amount"],
                    r["rate"],
                    str(Decimal(r["paise"]) / 100),
                ]
            )
        return Response(
            buf.getvalue().encode("utf-8-sig"), media_type="text/csv", headers=headers
        )
    import pymupdf

    with pymupdf.open() as doc:
        for start in range(0, max(1, len(rows)), 13):
            p = doc.new_page()

            def text(x, y, s, size=10, bold=False, color=(0.04, 0.21, 0.25)):
                p.insert_text(
                    (x, y),
                    s,
                    fontsize=size,
                    fontname="hebo" if bold else "helv",
                    color=color,
                )

            p.draw_rect((0, 0, 595, 90), fill=(0.03, 0.2, 0.24), color=None)
            text(
                32,
                31,
                "VISAPILOT     /     EXPENSE REPORT",
                10,
                True,
                (0.56, 0.9, 0.81),
            )
            text(
                32,
                67,
                data["destination"] + "   /   " + str(len(rows)) + " purchases",
                21,
                True,
                (1, 1, 1),
            )
            for i, (label, n) in enumerate(
                [("BUDGET", b), ("SPENT", spent), ("BALANCE", b - spent if b else None)]
            ):
                text(32 + 178 * i, 116, label + "   INR", 9, True)
                text(
                    32 + 178 * i, 136, money(n) if n is not None else "Unset", 12, True
                )
            for i, c in enumerate(
                ["Stay", "Meals", "Transport", "Activities", "Other"]
            ):
                text(32 + 108 * i, 164, c, 9, True)
                text(32 + 108 * i, 178, money(data["totals"].get(c, 0)), 9)
            for x, v in [
                (32, "Date"),
                (108, "Description / category"),
                (330, "Purchase / rate"),
                (471, "INR"),
            ]:
                text(x, 208, v, 9, True)
            for j, r in enumerate(rows[start : start + 13]):
                y = 216 + 44 * j
                if not j % 2:
                    p.draw_rect(
                        (26, y, 565, y + 43), fill=(0.93, 0.97, 0.96), color=None
                    )
                text(32, y + 17, r["day"], 9)
                p.insert_htmlbox(
                    (106, y + 2, 320, y + 29),
                    escape(re.sub(r"(\S{25})(?=\S)", r"\1 ", r["label"])),
                    css="*{font:9pt sans-serif}",
                )
                text(108, y + 38, r["category"], 8)
                text(330, y + 17, r["currency"] + " " + r["amount"], 9)
                text(330, y + 32, "x " + r["rate"], 8)
                text(471, y + 17, money(r["paise"]), 9, True)
            text(
                32,
                815,
                "INR totals use the rate entered for each purchase.     /     Page "
                + str(len(doc)),
                9,
            )
        return Response(
            doc.tobytes(garbage=4, deflate=True),
            media_type="application/pdf",
            headers=headers,
        )
