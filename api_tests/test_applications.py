import asyncio
import unittest
from unittest.mock import patch
from uuid import uuid4

from sqlalchemy import create_engine
from sqlalchemy.pool import StaticPool
from backend.api import auth
from backend.api.main import app
from backend.database.models import VisaApplication
from test_api import client

URL = "/api/v1/applications"
TRIP = dict(destination="Japan", arrival="2027-03-15", departure="2027-03-25")


def change(url, **data):
    return asyncio.run(client.request("PATCH", url, json=data))


class ApplicationTests(unittest.TestCase):
    def setUp(self):
        db = create_engine("sqlite://", poolclass=StaticPool, connect_args={"check_same_thread":False})
        self.addCleanup(db.dispose)
        VisaApplication.__table__.create(db)
        self.enterContext(patch.object(auth,"get_engine",return_value=db))
        self.enterContext(patch.object(auth,"signing_key",return_value=b"t"*64))
        self.owner = auth.Account(id=uuid4(), email="one@example.com")
        self.enterContext(patch.dict(app.dependency_overrides,{auth.current_user:lambda:self.owner}))

    def create(self):
        r=client.post(URL,json=TRIP)
        self.assertEqual(r.status_code,201,r.text)
        self.assertEqual(r.json()["status"],"draft")
        self.assertNotIn("user_id",r.json())
        return URL+"/"+r.json()["id"]

    def test_auth(self):
        with patch.dict(app.dependency_overrides,clear=True):
            item=URL+"/"+str(uuid4())
            for response in (client.get(URL),client.get(item),client.post(URL,json=TRIP),
                             change(item,status="ready")):
                self.assertEqual(response.status_code,401)

    def test_isolation(self):
        url=self.create()
        first=self.owner
        self.owner=auth.Account(id=uuid4(),email="two@example.com")
        self.assertEqual(client.get(URL).json(),[])
        self.assertEqual(client.get(url).status_code,404)
        self.assertEqual(change(url,status="archived").status_code,404)
        self.owner=first
        self.assertEqual(client.get(url).json()["status"],"draft")

    def test_edit_and_history(self):
        url=self.create()
        self.create()
        self.assertEqual(change(url,status="archived").json()["arrival"],TRIP["arrival"])
        self.assertEqual(client.get(URL+"?status=archived").json()[0]["id"],url.split("/")[-1])
        self.assertEqual(len(client.get(URL+"?limit=1&offset=1").json()),1)
        self.assertEqual(change(url,status="draft",arrival=None).json()["arrival"],None)
        self.assertEqual(client.get(URL+"?status=archived").json(),[])

    def test_dates(self):
        url=self.create()
        self.assertEqual(change(url,departure="2027-03-01").status_code,422)
        self.assertEqual(client.get(url).json()["departure"],TRIP["departure"])
        self.assertEqual(client.post(URL,json=dict(TRIP,arrival=123)).status_code,422)

    def test_invalid(self):
        url=self.create()
        for data in ({},{"status":"approved"},{"user_id":str(uuid4())},{"destination":None}):
            self.assertEqual(change(url,**data).status_code,422)
        self.assertEqual(client.post(URL,json=dict(TRIP,user_id=str(uuid4()))).status_code,422)
        self.assertEqual(client.get(URL+"?limit=200").status_code,422)

    def test_draft(self):
        r=client.post(URL,json={"destination":"Singapore"})
        self.assertEqual(r.status_code,201)
        self.assertIsNone(r.json()["departure"])
