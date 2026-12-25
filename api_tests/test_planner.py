import unittest
from unittest.mock import patch
from uuid import uuid4
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.pool import StaticPool
from backend.api import auth, applications, planner
from backend.database.models import VisaApplication, TripPlan


class PlannerTests(unittest.TestCase):
    def setUp(self):
        db = create_engine(
            "sqlite://", poolclass=StaticPool, connect_args={"check_same_thread": False}
        )
        self.addCleanup(db.dispose)
        for table in (VisaApplication, TripPlan):
            table.__table__.create(db)
        self.enterContext(patch.object(auth, "get_engine", return_value=db))
        app = FastAPI()
        app.include_router(applications.router)
        self.owner = auth.Account(id=uuid4(), email="example@example.com")
        app.dependency_overrides[auth.current_user] = lambda: self.owner
        self.client = TestClient(app)
        trip = dict(destination="Japan", arrival="2027-01-01", departure="2027-01-08")
        self.options = dict(**trip, budget=50000, pace="Balanced", interest="Food")
        self.base = "/api/v1/applications"
        self.url = (
            self.base
            + "/"
            + self.client.post(self.base, json=trip).json()["id"]
            + "/itinerary"
        )

    def test_roundtrip(self):
        c = self.client
        data = c.post(self.url, json=self.options).json()
        self.assertEqual(sum(data.pop("allocation").values()), 50000)
        self.assertEqual(len(data["days"]), 8)
        data["days"][0]["morning"] = "Visit a garden"
        self.assertEqual(c.put(self.url, json=data).status_code, 200)
        self.assertEqual(c.put(self.url, json=data).status_code, 409)
        self.assertEqual(c.get(self.url).json()["days"], data["days"])
        import pymupdf

        with pymupdf.open(
            stream=c.post(self.url + "/pdf", json=data).content, filetype="pdf"
        ) as pdf:
            self.assertEqual(len(pdf), 3)
            self.assertIn("Visit a garden", pdf[0].get_text())
        self.owner = auth.Account(id=uuid4(), email="second@example.com")
        for method in ("get", "put", "post"):
            self.assertEqual(
                c.request(
                    method,
                    self.url,
                    json=(
                        None
                        if method == "get"
                        else data if method == "put" else self.options
                    ),
                ).status_code,
                404,
            )

    def test_draft(self):
        with patch.object(planner, "ai", side_effect=ValueError()):
            r = self.client.post(self.url, json=dict(self.options, gemini=True))
            self.assertEqual(r.json()["source"], "Local fallback")
        self.assertIsNone(self.client.get(self.url).json())
        self.assertEqual(
            self.client.post(self.url, json=dict(self.options, budget=-1)).status_code,
            422,
        )
        self.assertEqual(
            self.client.post(
                self.url, json=dict(self.options, departure="2027-01-12")
            ).status_code,
            409,
        )

    def test_structured_provider(self):
        import httpx, json

        payload = dict(
            stay="Stay near Ueno",
            tip="Group stops",
            days=[dict(morning="A", afternoon="B", evening="C")] * 8,
        )
        with patch.dict(
            planner.os.environ, {"GEMINI_API_KEY": "test", "GEMINI_MODEL": "test"}
        ), patch.object(
            planner.httpx,
            "post",
            return_value=httpx.Response(
                200,
                request=httpx.Request("POST", "https://example.com"),
                json={
                    "candidates": [
                        {"content": {"parts": [{"text": json.dumps(payload)}]}}
                    ]
                },
            ),
        ) as send:
            a = self.client.post(self.url, json=dict(self.options, gemini=True))
            self.assertEqual(a.json()["source"], "Gemini")
            self.assertNotIn("2027-01-01", str(send.call_args))
            self.assertNotIn(str(self.owner.id), str(send.call_args))
