import asyncio
import unittest
from unittest.mock import patch
from uuid import uuid4

from sqlalchemy import create_engine, select
from sqlalchemy.pool import StaticPool
from backend.api import auth, chat
from backend.api.main import app
from backend.database.models import Base, User, UserProfile, ChatSession, ChatMessage
from test_api import client

URL="/api/v1/chat/saved"
PROFILE="/api/v1/profile"
BODY=dict(destination="Japan", question="Visa fees?")

def call(method,url,**kwargs):
    return asyncio.run(client.request(method,url,**kwargs))

class SavedTests(unittest.TestCase):
    def setUp(self):
        db=create_engine("sqlite://",poolclass=StaticPool,connect_args={"check_same_thread":False})
        self.db=db
        self.addCleanup(db.dispose)
        with db.connect() as c:
            c.connection.driver_connection.create_function("btrim",1,str.strip)
            c.exec_driver_sql("PRAGMA foreign_keys=ON")
        Base.metadata.create_all(db,tables=[x.__table__ for x in (User,UserProfile,ChatSession,ChatMessage)])
        self.a=auth.Account(id=uuid4(),email="a@example.com")
        self.b=auth.Account(id=uuid4(),email="b@example.com")
        self.owner=self.a
        with db.begin() as c:
            for u in [self.a,self.b]:
                c.execute(User.__table__.insert().values(id=u.id,email=u.email,password_hash="dummy"))
        self.enterContext(patch.object(auth,"get_engine",return_value=db))
        self.enterContext(patch.object(auth,"signing_key",return_value=b"k"*64))
        self.enterContext(patch.dict(app.dependency_overrides,{auth.current_user:lambda:self.owner}))
        self.worker=self.enterContext(patch.object(chat,"send",side_effect=lambda p:
            dict(answer="sample",sources=[{"ids":["[S1]"],"url":"https://example.com"}],
                 last=["fees"],student=True,provider="local")))

    def start(self):
        r=client.post(URL,json=BODY)
        self.assertEqual(r.status_code,200,r.text)
        return r.json()["session_id"]

    def test_profile(self):
        r=call("PATCH",PROFILE,json={"display_name":"Demo","nationality_code":"IND"})
        self.assertEqual(r.json()["nationality_code"],"IND")
        self.owner=self.b
        self.assertIsNone(client.get(PROFILE).json()["display_name"])
        self.owner=self.a
        self.assertEqual(call("PATCH",PROFILE,json={"nationality_code":None}).json()["display_name"],"Demo")
        self.assertIsNone(client.get(PROFILE).json()["nationality_code"])

    def test_validation(self):
        for data in [{},{"user_id":str(self.b.id)},{"display_name":" "},{"nationality_code":"123"}]:
            self.assertEqual(call("PATCH",PROFILE,json=data).status_code,422)

    def test_resume(self):
        sid=self.start()
        response=client.post(URL,json=dict(BODY,session_id=sid,question="Repeat that"))
        self.assertEqual(response.json()["turns_retained"],2)
        payload=self.worker.call_args.args[0]
        self.assertEqual(payload["last"],["fees"])
        self.assertTrue(payload["student"])
        self.assertNotIn("session_id",payload)
        turns=client.get(URL+"/"+sid+"?offset=1").json()["turns"]
        self.assertEqual(turns[0]["question"],"Repeat that")
        self.assertTrue(turns[0]["sources"])
        self.assertEqual(client.get(URL).json()[0]["session_id"],sid)

    def test_isolation(self):
        sid=self.start()
        self.owner=self.b
        self.assertEqual(client.get(URL).json(),[])
        for method in ["GET","DELETE"]:
            self.assertEqual(call(method,URL+"/"+sid).status_code,404)
        self.assertEqual(client.post(URL,json=dict(BODY,session_id=sid)).status_code,404)
        self.assertEqual(self.worker.call_count,1)
        self.owner=self.a
        self.assertEqual(client.post(URL,json=dict(BODY,session_id=sid,destination="UAE")).status_code,409)

    def test_delete(self):
        sid=self.start()
        self.assertTrue(call("DELETE",URL+"/"+sid).json()["deleted"])
        self.assertEqual(client.get(URL+"/"+sid).status_code,404)
        with self.db.connect() as c:
            self.assertFalse(c.execute(select(ChatMessage)).first())

    def test_auth(self):
        with patch.dict(app.dependency_overrides,clear=True):
            for method,url in [("GET",PROFILE),("PATCH",PROFILE),("POST",URL),("GET",URL),
                               ("GET",URL+"/"+uuid4().hex),("DELETE",URL+"/"+uuid4().hex)]:
                self.assertEqual(call(method,url).status_code,401)

    def test_saved_ids(self):
        from uuid import UUID
        compact = self.start()
        dashed = str(UUID(compact))
        for sid in [compact, dashed]:
            self.assertEqual(client.get(URL+"/"+sid).json()["session_id"],compact)
            self.assertEqual(client.post(URL,json=dict(BODY,session_id=sid)).status_code,200)
        self.assertEqual(client.get(URL+"/invalid").status_code,422)
        self.assertEqual(call("DELETE",URL+"/"+dashed).status_code,200)

    def test_swagger_id_schema(self):
        path = app.openapi()["paths"][URL+"/{session_id}"]
        for method in ["get","delete"]:
            schema = next(p["schema"] for p in path[method]["parameters"] if p["name"]=="session_id")
            self.assertNotIn("format",schema)
            self.assertRegex("a"*32,schema["pattern"])
            self.assertRegex(str(uuid4()),schema["pattern"])

    def test_worker_failure(self):
        self.worker.side_effect=chat.HTTPException(503,"offline")
        self.assertEqual(client.post(URL,json=BODY).status_code,503)
        self.assertEqual(client.get(URL).json(),[])
