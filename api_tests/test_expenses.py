import unittest
from unittest.mock import patch
from uuid import uuid4
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.pool import StaticPool
from backend.api import auth, applications
from backend.database.models import Expense, TripPlan, VisaApplication
import pymupdf
import httpx


class ExpenseTests(unittest.TestCase):
    def setUp(self):
        db = create_engine(
            "sqlite://", poolclass=StaticPool, connect_args={"check_same_thread": False}
        )
        self.addCleanup(db.dispose)
        for table in (VisaApplication, TripPlan, Expense):
            table.__table__.create(db)
        self.enterContext(patch.object(auth, "get_engine", return_value=db))
        app = FastAPI()
        app.include_router(applications.router)
        self.owner = auth.Account(id=uuid4(), email="expense@example.com")
        app.dependency_overrides[auth.current_user] = lambda: self.owner
        self.client = TestClient(app)
        trip = dict(destination="UAE", arrival="2027-01-07", departure="2027-01-17")
        self.base = "/api/v1/applications"
        self.trip = (
            self.base + "/" + self.client.post(self.base, json=trip).json()["id"]
        )
        self.url = self.trip + "/expenses"
        o = dict(**trip, budget=80000, pace="Packed", interest="Nature")
        draft = self.client.post(self.trip + "/itinerary", json=o).json()
        draft.pop("allocation")
        assert self.client.put(self.trip + "/itinerary", json=draft).status_code == 200
        self.item = dict(
            label="Lunch",
            category="Meals",
            amount="10.01",
            rate="22.5",
            currency="AED",
            day="2027-01-07",
        )

    def test_roundtrip(self):
        c = self.client
        r = c.post(self.url, json=self.item).json()
        self.assertEqual(r["budget"], 8000000)
        self.assertEqual(r["spent"], 22523)
        url = self.url + "/" + r["rows"][0]["id"]
        self.assertEqual(
            c.put(url, json=dict(self.item, amount="20")).json()["spent"], 45000
        )
        self.assertEqual(c.get(self.url).json()["totals"], {"Meals": 45000})
        self.assertEqual(c.delete(url).json()["spent"], 0)
        self.assertEqual(c.delete(url).status_code, 404)

    def test_privacy(self):
        c = self.client
        r = c.post(self.url, json=self.item).json()
        with patch.dict(
            "os.environ", {"GEMINI_API_KEY": "test", "GEMINI_MODEL": "test"}
        ), patch(
            "httpx.post",
            return_value=httpx.Response(
                200,
                request=httpx.Request("POST", "https://example.com"),
                json={
                    "candidates": [
                        {"content": {"parts": [{"text": "Check meal offers."}]}}
                    ]
                },
            ),
        ) as send:
            self.assertEqual(c.post(self.url + "/tips").json()["source"], "Gemini")
            for val in ("Lunch", "10.01", "2027-01-07", "22.5"):
                self.assertNotIn(val, str(send.call_args))
        self.owner = auth.Account(id=uuid4(), email="other@example.com")
        self.assertEqual(c.get(self.url).status_code, 404)
        self.assertEqual(c.get(self.url + "/report/pdf").status_code, 404)
        self.assertEqual(c.delete(self.url + "/" + r["rows"][0]["id"]).status_code, 404)

    def test_reports(self):
        c = self.client
        for i in range(14):
            c.post(self.url, json=dict(self.item, label="=demo"))
        csv = c.get(self.url + "/report/csv").content.decode("utf-8-sig")
        self.assertEqual(csv.count("'=demo"), 14)
        self.assertEqual(csv.count("225.23"), 14)
        with pymupdf.open(
            stream=c.get(self.url + "/report/pdf").content, filetype="pdf"
        ) as d:
            self.assertEqual(len(d), 2)
            self.assertIn("3,153.22", d[0].get_text())

    def test_validate(self):
        for fields in (
            dict(amount="-1"),
            dict(rate="0"),
            dict(currency="INR"),
            dict(currency="JPY"),
            dict(currency="USD"),
        ):
            self.assertEqual(
                self.client.post(self.url, json=dict(self.item, **fields)).status_code,
                422,
            )
