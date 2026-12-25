import unittest
from datetime import date,timedelta
from unittest.mock import patch
from uuid import uuid4

from sqlalchemy import create_engine
from sqlalchemy.pool import StaticPool
from backend.api import auth, history
from backend.api.main import app
from backend.database.models import Base, VisaApplication, Document, ReadinessReport, GeneratedForm
from test_api import client

class HistoryTests(unittest.TestCase):
    def setUp(self):
        db=create_engine("sqlite://",poolclass=StaticPool,connect_args={"check_same_thread":False})
        self.addCleanup(db.dispose)
        Base.metadata.create_all(db,tables=[m.__table__ for m in
            (VisaApplication,Document,ReadinessReport,GeneratedForm)])
        self.enterContext(patch.object(auth,"get_engine",return_value=db))
        self.enterContext(patch.object(auth,"signing_key",return_value=b"t"*64))
        self.owner=auth.Account(id=uuid4(),email="demo@example.com")
        self.enterContext(patch.dict(app.dependency_overrides,{auth.current_user:lambda:self.owner}))
        start=max(date(2027,3,15),date.today()+timedelta(days=1))
        self.trip=("Japan",start,start+timedelta(days=10))
        self.aid=uuid4()
        self.root="/api/v1/applications/"+str(self.aid)+"/"
        with auth.database() as session:
            session.add(VisaApplication(id=self.aid,user_id=self.owner.id,destination="Japan",
                                        arrival=self.trip[1],departure=self.trip[2]))
            session.commit()

    def test_login(self):
        with patch.dict(app.dependency_overrides,clear=True):
            self.assertEqual(client.get(self.root+"history").status_code,401)
            for path in ["readiness","documents","forms"]:
                self.assertEqual(client.post(self.root+path,json={"mode":"sample"}).status_code,401)

    def test_other_owner(self):
        self.owner=auth.Account(id=uuid4(),email="other@example.com")
        self.assertEqual(client.get(self.root+"history").status_code,404)
        for path in ["readiness","documents","forms"]:
            self.assertEqual(client.post(self.root+path,json={"mode":"sample"}).status_code,404)

    def test_form(self):
        pdf=client.post(self.root+"forms",json={"mode":"sample"})
        self.assertTrue(pdf.content.startswith(b"%PDF"))
        r=client.get(self.root+"history?kind=forms").json()
        self.assertNotIn("documents",r)
        self.assertEqual(r["forms"][0]["operation_id"],pdf.headers["X-Operation-ID"])
        self.assertEqual(r["forms"][0]["form_type"],"application-draft")

    def test_readiness(self):
        r=client.post(self.root+"readiness",files={"mode":(None,"sample")})
        self.assertEqual(r.status_code,200,r.text)
        h=client.get(self.root+"history").json()["readiness"][0]
        self.assertEqual(h["preparedness_points"],r.json()["preparedness_points"])
        self.assertEqual(h["source_mode"],"sample")

    def test_invalid_request(self):
        r=client.post(self.root+"forms",json={"mode":"sample","destination":"Singapore"})
        self.assertEqual(r.status_code,422)
        self.assertEqual(client.get(self.root+"history").json()["forms"],[])

    def test_metadata(self):
        history.store(self.owner,self.aid,self.trip,"classify",["bank_statement","sensitive-text"])
        with auth.database() as db:
            db.get(VisaApplication,self.aid).destination="Singapore"
            db.commit()
        r=client.get(self.root+"history")
        self.assertNotIn("sensitive-text",r.text)
        self.assertEqual(r.json()["documents"][0]["trip_destination"],"Japan")
        with self.assertRaises(history.HTTPException) as exc:
            history.store(self.owner,self.aid,self.trip,"classify",["insurance"])
        self.assertEqual(exc.exception.status_code,409)

    def test_archived(self):
        with auth.database() as db:
            db.get(VisaApplication,self.aid).status="archived"
            db.commit()
        self.assertEqual(client.post(self.root+"forms",json={"mode":"sample"}).status_code,409)
        self.assertEqual(client.get(self.root+"history").status_code,200)
