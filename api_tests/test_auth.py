import unittest
from unittest.mock import patch
from secrets import token_bytes, token_urlsafe
from collections import deque
from sqlalchemy import create_engine, update, select
from sqlalchemy.pool import StaticPool
from backend.api import auth
from backend.auth import security
from backend.database.models import User
from test_api import client

PREFIX = "/api/v1/auth/"


class AuthTests(unittest.TestCase):
    def setUp(self):
        self.engine = create_engine("sqlite://", poolclass=StaticPool,
                                    connect_args={"check_same_thread":False})
        self.addCleanup(self.engine.dispose)
        with self.engine.connect() as c:
            c.connection.driver_connection.create_function("btrim",1,str.strip)
        User.__table__.create(self.engine)
        self.secret = token_bytes(64)
        self.enterContext(patch.object(auth,"get_engine",return_value=self.engine))
        self.enterContext(patch.object(auth,"signing_key",return_value=self.secret))
        self.enterContext(patch.object(auth,"_recent",deque()))
        self.data = {"email":"Test@example.com","password":token_urlsafe(20)}

    def post(self, action, **extra):
        return client.post(PREFIX+action,json=self.data | extra)

    def me(self, token):
        return client.get(PREFIX+"me",headers={"Authorization":"Bearer "+token})

    def test_flow(self):
        r = self.post("register")
        self.assertEqual(r.status_code,201)
        self.assertEqual(set(r.json()),{"id","email"})
        self.assertEqual(self.post("register",email="test@example.com").status_code,409)
        with self.engine.connect() as c:
            self.assertTrue(c.scalar(select(User.password_hash)).startswith("$argon2id$"))
        token = self.post("login").json()["access_token"]
        self.assertEqual(self.me(token).json(), r.json())
        with self.engine.begin() as c:
            c.execute(update(User).values(is_active=False))
        self.assertEqual(self.me(token).status_code,401)
        self.assertEqual(self.post("login").status_code,401)

    def test_validation(self):
        for fields in [dict(password="private"),dict(email="bad"),dict(is_active=True)]:
            r = self.post("register",**fields)
            self.assertEqual(r.status_code,422)
            self.assertNotIn(fields.get("password",self.data["password"]),r.text)

    def test_invalid_login(self):
        self.post("register")
        a=self.post("login",password=token_urlsafe(20))
        b=self.post("login",email="other@example.com")
        self.assertEqual(a.status_code,401)
        self.assertEqual(a.json(),b.json())

    def test_token(self):
        self.post("register")
        self.assertEqual(client.get(PREFIX+"me").status_code,401)
        with self.engine.connect() as c:
            uid=c.scalar(select(User.id))
        with patch.object(security,"TTL",-1):
            self.assertEqual(self.me(security.issue(uid,self.secret)).status_code,401)
        self.assertEqual(self.me(security.issue(uid,token_bytes(64))).status_code,401)

    def test_missing_key(self):
        auth.signing_key.side_effect=ValueError("private")
        self.assertEqual(self.post("register").status_code,503)

    def test_limit(self):
        auth._recent.extend([auth.monotonic()]*30)
        self.assertEqual(self.post("login").status_code,429)
