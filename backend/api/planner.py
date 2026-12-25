"""Private itinerary drafts. Only structured preferences go to Gemini."""

from datetime import date, datetime, timezone
from html import escape
import json
import os
from pathlib import Path
import re
from typing import Literal, Annotated
from uuid import UUID

from .gemini_settings import settings
from fastapi import HTTPException, Response
import httpx
from pydantic import BaseModel, Field, ConfigDict, StrictBool

from .applications import router, Owner, owned, require_row, database
from ..database.models import TripPlan

# Base, accommodation, local tip, and neighbourhood outings by interest.
GUIDES = {
    "Japan": (
        "Tokyo",
        "Compare station-side hotels in Ueno and Asakusa.",
        "Group stops on the same railway line. Leave time for station transfers.",
        [
            "Asakusa and Senso-ji",
            "Tokyo National Museum in Ueno",
            "Meiji Shrine and Harajuku",
        ],
        [
            "Tsukiji Outer Market",
            "Ameyoko food stalls",
            "Depachika food halls in Ginza",
        ],
        ["Shinjuku Gyoen", "Ueno Park", "Sumida riverside"],
    ),
    "Singapore": (
        "Singapore",
        "Compare hotels near Bugis and Lavender MRT.",
        "Plan an indoor alternative for afternoon rain.",
        [
            "National Gallery Singapore",
            "Kampong Glam heritage walk",
            "Chinatown and Telok Ayer",
        ],
        ["Maxwell Food Centre", "Tekka Centre", "Katong food walk"],
        ["Botanic Gardens", "Gardens by the Bay", "Southern Ridges"],
    ),
    "Thailand": (
        "Bangkok",
        "Compare riverside stays and hotels near Siam BTS.",
        "Group river stops together and allow extra time for road traffic.",
        ["Wat Pho", "Bangkok National Museum", "Jim Thompson House"],
        ["Yaowarat street food", "Or Tor Kor Market", "Bang Rak food walk"],
        ["Lumphini Park", "Benjakitti Park", "Chao Phraya riverside"],
    ),
    "UAE": (
        "Dubai",
        "Compare metro-accessible stays in Bur Dubai and Al Barsha.",
        "Schedule outdoor walks early and leave the middle of the day for indoor stops.",
        [
            "Al Fahidi Historical Neighbourhood",
            "Dubai Creek abra ride",
            "Etihad Museum",
        ],
        ["Deira Spice Souk", "Al Karama food walk", "Al Seef cafes"],
        ["Kite Beach", "Dubai Marina walk", "Creek Park"],
    ),
}


class Options(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    destination: Literal["Japan", "Thailand", "UAE", "Singapore"]
    arrival: date
    departure: date
    budget: int = Field(ge=1, le=100000000, strict=True)
    interest: Literal["Culture", "Food", "Nature"]
    pace: Literal["Relaxed", "Balanced", "Packed"]
    gemini: StrictBool = False


class Day(BaseModel):
    model_config = ConfigDict(
        extra="forbid", str_strip_whitespace=True, str_min_length=1, str_max_length=180
    )
    morning: str
    afternoon: str
    evening: str
    pins: dict[
        Literal["morning", "afternoon", "evening"],
        tuple[
            Annotated[float, Field(ge=-85, le=85)],
            Annotated[float, Field(ge=-180, le=180)],
        ]
        | None,
    ] = Field(default_factory=dict)


class Plan(Options):
    days: list[Day] = Field(min_length=1, max_length=31)
    stay: str = Field(min_length=1, max_length=260)
    tip: str = Field(min_length=1, max_length=260)
    source: Literal["Local", "Gemini", "Local fallback"]
    version: str | None = Field(None, max_length=64)


def check(t, o):
    if (t.destination, t.arrival, t.departure) != (
        o.destination,
        o.arrival,
        o.departure,
    ):
        raise HTTPException(
            409, "Trip details changed. Refresh and generate a new plan."
        )
    n = (o.departure - o.arrival).days + 1
    if not 1 <= n <= 31 or (isinstance(o, Plan) and len(o.days) != n):
        raise HTTPException(422, "Choose a trip of 1–31 days with one entry per day.")
    return n


def amounts(o):
    # Suggested allocation, not a price prediction.
    stay = o.budget * 40 // 100 if o.arrival != o.departure else 0
    food = (o.budget - stay) * 4 // 10
    transit = (o.budget - stay) * 2 // 10
    return dict(
        Stay=stay,
        Meals=food,
        Transport=transit,
        Activities=o.budget - stay - food - transit,
    )


class Issue(Exception):
    """Messages in this exception are fixed, safe labels only."""


def schema(n):
    fields = ["morning", "afternoon", "evening"]
    return {
        "type": "object",
        "required": ["stay", "tip", "days"],
        "properties": {
            "stay": {"type": "string"},
            "tip": {"type": "string"},
            "days": {
                "type": "array",
                "minItems": n,
                "maxItems": n,
                "items": {
                    "type": "object",
                    "required": fields,
                    "properties": {k: {"type": "string"} for k in fields},
                },
            },
        },
    }


def ai(o, n, city):
    key, model = settings()
    if not key:
        raise Issue(
            "The API server could not find GEMINI_API_KEY. Check the project .env file."
        )
    if not key.isascii() or not key.isprintable() or " " in key:
        raise Issue("Check the formatting of GEMINI_API_KEY in .env.")
    if not re.fullmatch(r"[a-zA-Z0-9_.-]+", model):
        raise Issue("Check GEMINI_MODEL in .env. Use a model ID.")
    prompt = (
        f"Plan {n} days based in {city}, {o.destination}, arrival month {o.arrival.month}. "
        f"Total INR {o.budget} excluding flights. Focus {o.interest}, pace {o.pace}. "
        "Return only JSON with stay (suggest areas), tip (local planning advice), "
        "days (array of objects with morning, afternoon, evening strings). "
        "Use short English phrases under 120 characters, group nearby attractions, "
        "vary each day, allow time for arrival and departure. No prices, URLs or visa advice."
    )
    r = httpx.post(
        f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent",
        headers={"x-goog-api-key": key},
        timeout=httpx.Timeout(70, connect=10),
        json={
            "contents": [{"parts": [{"text": prompt}]}],
            "generationConfig": {
                "responseMimeType": "application/json",
                "responseJsonSchema": schema(n),
            },
        },
    )
    if r.is_error:
        code = r.status_code
        reason = {
            400: "Request rejected. Check the key and model settings.",
            401: "Check your API key.",
            403: "Access denied. Check key permissions.",
            404: "Check GEMINI_MODEL and its availability.",
            429: "Rate or quota limit reached. Check usage before retrying.",
            503: "Service busy. Try again later.",
        }.get(code, "Request failed. Try again later.")
        if code in (400, 403) and "API_KEY_INVALID" in r.text:
            reason = "API key rejected. Check GEMINI_API_KEY."
        raise Issue(f"Gemini HTTP {code}. {reason}")
    r.raise_for_status()
    reply = r.json()
    if reply.get("promptFeedback", {}).get("blockReason"):
        raise Issue("Gemini blocked this request.")
    candidate = reply["candidates"][0]
    if candidate.get("finishReason") == "MAX_TOKENS":
        raise Issue("Gemini stopped at the output limit.")
    if candidate.get("finishReason", "STOP") != "STOP":
        raise Issue("Gemini stopped before completing the itinerary.")
    raw = "".join(
        part.get("text", "")
        for part in candidate["content"]["parts"]
        if not part.get("thought")
    ).strip()
    result = json.loads(raw.removeprefix("```json").removesuffix("```").strip())
    for day in result["days"]:
        day.pop("pins", None)
    if len(result["days"]) != n:
        raise Issue(f"Gemini returned the wrong number of days. Expected {n}.")

    return Plan(
        **o.model_dump(),
        source="Gemini",
        **{k: result[k] for k in ("days", "stay", "tip")},
    )


def generate(o, n, diagnostics=None):
    city, stay, tip, *groups = GUIDES[o.destination]
    if o.gemini:
        try:
            plan = ai(o, n, city)
            if len(plan.days) == n:
                return plan
            reason = "Gemini returned an incomplete plan."
        except Issue as exc:
            reason = str(exc)
        except httpx.TimeoutException:
            reason = "Gemini request timed out. Try again later."
        except httpx.HTTPError:
            reason = "Could not reach Gemini. Check the server network connection."
        except OSError:
            reason = "Could not read the project settings."
        except (ValueError, KeyError, TypeError, IndexError, AttributeError):
            reason = (
                "Gemini returned an unreadable or invalid itinerary. Try regenerating."
            )
        if diagnostics is not None:
            diagnostics["notice"] = reason
    focus = groups.pop(["Culture", "Food", "Nature"].index(o.interest))
    stops = [x for pair in zip(focus, groups[0], groups[1]) for x in pair]
    days = []
    for i in range(n):
        a = stops[(3 * i + i // 3) % 9]
        b = stops[(3 * i + i // 3 + 1) % 9]
        days.append(
            Day(
                morning=("Arrival and bags, then " if not i else "Explore ") + a,
                afternoon=(
                    "Slow lunch and free time nearby"
                    if o.pace == "Relaxed"
                    else "Visit " + b
                ),
                evening=(
                    "Collect bags and depart"
                    if i == n - 1
                    else (
                        "Dinner and a neighbourhood walk"
                        if o.pace == "Packed"
                        else "Local dinner and rest"
                    )
                ),
            )
        )
    return Plan(
        **o.model_dump(),
        days=days,
        stay=stay,
        tip=tip,
        source="Local fallback" if o.gemini else "Local",
    )


path = "/{application_id}/itinerary"


def output(plan):
    return {**plan.model_dump(), "allocation": amounts(plan)}


@router.get(path)
def read_plan(application_id: UUID, owner: Owner):
    with database() as db:
        require_row(db, owned(owner, application_id))
        row = db.get(TripPlan, application_id)
        return output(Plan(**row.payload)) if row else None


@router.post(path)
def draft_plan(application_id: UUID, data: Options, owner: Owner):
    with database() as db:
        n = check(require_row(db, owned(owner, application_id)), data)
        row = db.get(TripPlan, application_id)
        version = row.payload["version"] if row else None
    details = {}
    result = output(generate(data, n, details).model_copy(update={"version": version}))
    return {**result, **details}


@router.put(path)
def store_plan(application_id: UUID, data: Plan, owner: Owner):
    from uuid import uuid4

    with database() as db:
        check(require_row(db, owned(owner, application_id).with_for_update()), data)
        row = db.get(TripPlan, application_id)
        if (row.payload["version"] if row else None) != data.version:
            raise HTTPException(
                409, "Saved plan changed elsewhere. Reload before editing."
            )
        data.version = str(uuid4())
        if row is None:
            row = TripPlan(application_id=application_id)
        row.payload = data.model_dump(mode="json")
        row.updated_at = datetime.now(timezone.utc)
        db.add(row)
        db.commit()
    return output(data)


@router.post(path + "/pdf")
def export_plan(application_id: UUID, data: Plan, owner: Owner):
    import pymupdf
    from datetime import timedelta

    with database() as db:
        check(require_row(db, owned(owner, application_id)), data)
    from math import cos, radians, hypot
    from urllib.parse import urlencode

    assets = Path(__file__).resolve().parents[2] / "frontend/src/kmap"
    catalog = json.loads((assets / "places.json").read_text(encoding="utf8"))[
        data.destination
    ]

    def norm(s):
        return " " + re.sub("[^a-z0-9]+", " ", s.lower()).strip() + " "

    def find(d, k):
        if k in d.pins:
            return d.pins[k]
        return next(
            ((y, x) for name, y, x in catalog if norm(name) in norm(getattr(d, k))),
            None,
        )

    teal = (0, 0.40, 0.36)
    ink = (0.05, 0.18, 0.23)
    white = (1, 1, 1)
    pale = (0.92, 0.97, 0.96)
    muted = (0.29, 0.39, 0.42)

    def box(x, y, w, h, color):
        page.draw_rect((x, y, x + w, y + h), fill=color, color=None)

    def text(x, y, label, size=10, color=ink, bold=False):
        page.insert_text(
            (x, y),
            label,
            fontname="hebo" if bold else "helv",
            fontsize=size,
            color=color,
        )

    def block(rect, label, size=10):
        page.insert_htmlbox(
            rect,
            escape(label),
            css=f"*{{font-family:sans-serif;color:#133641;font-size:{size}pt;overflow-wrap:anywhere}}",
        )

    def diagram(pins, x, y):
        box(x, y, 152, 119, pale)
        text(x + 10, y + 14, "ROUTE  /  N UP", 8, teal, True)
        if not pins:
            text(x + 12, y + 62, "No locations pinned", 10, muted)
            return
        pts = list(pins.values())
        lat, lon = pts[0]
        xy = [
            ((b - lon) * cos(radians(lat)) * 111.2, (lat - a) * 111.2) for a, b in pts
        ]
        xs, ys = zip(*xy)
        scale = min(
            112 / max(0.001, max(xs) - min(xs)), 54 / max(0.001, max(ys) - min(ys))
        )
        cx, cy = (min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2
        pixels = [(x + 76 + (a - cx) * scale, y + 55 + (b - cy) * scale) for a, b in xy]
        for a, b in zip(pixels, pixels[1:]):
            page.draw_line(a, b, color=teal, width=1.7, dashes="[4 2] 0")
        for i, (a, b) in zip(pins, pixels):
            page.draw_circle((a, b), 8, color=white, fill=teal)
            text(a - 2.5, b + 3, str(i), 9, white, True)
        dist = sum(hypot(a - c, b - d) for (a, b), (c, d) in zip(xy, xy[1:]))
        text(x + 10, y + 110, f"{dist:.1f} km" if len(pins) > 1 else "1 pin", 9, muted)
        fmt = lambda pair: f"{pair[0]},{pair[1]}"
        params = {"api": "1", "destination": fmt(pts[-1])}
        if len(pts) > 1:
            params["origin"] = fmt(pts[0])
        if len(pts) > 2:
            params["waypoints"] = fmt(pts[1])
        text(x + 72, y + 110, "Google Maps >", 9, teal, True)
        page.insert_link(
            {
                "kind": pymupdf.LINK_URI,
                "from": pymupdf.Rect(x + 68, y + 96, x + 152, y + 119),
                "uri": "https://www.google.com/maps/dir/?" + urlencode(params),
            }
        )

    with pymupdf.open() as doc:
        for i, d in enumerate(data.days):
            if i % 3 == 0:
                page = doc.new_page()
                box(0, 0, 595, 92, ink)
                page.insert_image(
                    (370, 0, 595, 92),
                    filename=str(assets / (data.destination + ".jpg")),
                    keep_proportion=False,
                )
                text(
                    30, 24, "VISAPILOT    /    TRAVEL PLAN", 9, (0.56, 0.89, 0.8), True
                )
                text(30, 53, data.destination, 24, white, True)
                text(
                    30,
                    75,
                    f"{data.arrival}  to  {data.departure}    /    {data.interest}  ·  {data.pace}  ·  {data.source} draft",
                    10,
                    white,
                )
                text(30, 111, f"INR {data.budget:,} excluding flights", 11, teal, True)
                text(
                    30,
                    127,
                    "    /    ".join(f"{k} {v:,}" for k, v in amounts(data).items()),
                    9,
                    ink,
                )
                block((30, 133, 565, 201), data.stay + "   ·   " + data.tip, 9)
                text(
                    30,
                    806,
                    "Straight lines between approximate pins. Check locations, travel times and opening hours.",
                    9,
                    muted,
                )
                text(30, 823, "Travel draft only   /   Links open Google Maps", 8, teal)
                text(518, 823, f"{len(doc)} / {(len(data.days)+2)//3}", 9, ink, True)
            y = 207 + 195 * (i % 3)
            page.draw_line((30, y), (565, y), color=(0.79, 0.86, 0.85))
            text(
                30,
                y + 22,
                f"Day {i+1}   /   "
                + (data.arrival + timedelta(days=i)).strftime("%a, %d %b %Y"),
                14,
                teal,
                True,
            )
            pins = {}
            for j, k in enumerate(("morning", "afternoon", "evening"), 1):
                a = y + 36 + (j - 1) * 48
                point = find(d, k)
                if point:
                    pins[j] = point
                page.draw_circle(
                    (39, a + 9), 8, color=None, fill=teal if point else muted
                )
                text(36.5, a + 12, str(j), 9, white, True)
                text(54, a + 12, k.title(), 9, muted, True)
                val = getattr(d, k)
                block((110, a, 402, a + 47), re.sub(r"(\S{32})(?=\S)", r"\1 ", val), 10)
            diagram(pins, 413, y + 36)
        return Response(
            doc.tobytes(garbage=4, deflate=True),
            media_type="application/pdf",
            headers={
                "Cache-Control": "no-store",
                "Content-Disposition": "attachment; filename=itinerary.pdf",
            },
        )
