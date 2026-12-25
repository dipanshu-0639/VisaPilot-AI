import unittest
from collections import OrderedDict
from unittest.mock import patch
from uuid import uuid4
from backend.api import auth, chat
from backend.api.main import app
from test_api import client

ROOT = "/api/v1/"
POST = ["visa/check","passport/scan","documents/classify","documents/verify",
        "photo/validate","readiness","forms/worksheet","forms/generate","chat","chat/clear"]


class AccessTests(unittest.TestCase):
    def setUp(self):
        self.enterContext(patch.object(auth,"signing_key",return_value=b"a"*64))
        self.enterContext(patch.object(chat,"SESSIONS",OrderedDict()))

    def test_private(self):
        for path in POST:
            with self.subTest(path=path):
                response=client.post(ROOT+path,json={})
                self.assertEqual(response.status_code,401)
                self.assertEqual(response.headers['www-authenticate'],'Bearer')
        for path in ['passport/status','chat/status','auth/me']:
            self.assertEqual(client.get(ROOT+path).status_code,401)

    def test_docs(self):
        paths=app.openapi()['paths']
        for path in POST:
            self.assertTrue(paths[ROOT+path]['post']['security'])
        for path in ['health','countries','database/health']:
            self.assertFalse(paths[ROOT+path]['get'].get('security'))
        for path in ['auth/register','auth/login']:
            self.assertFalse(paths[ROOT+path]['post'].get('security'))

    def test_invalid(self):
        r=client.post(ROOT+'chat',json={},headers={'Authorization':'Bearer invalid'})
        self.assertEqual(r.status_code,401)

    def test_ownership(self):
        a=auth.Account(id=uuid4(),email='a@example.com')
        b=auth.Account(id=uuid4(),email='b@example.com')
        account=a
        self.enterContext(patch.dict(app.dependency_overrides,{auth.current_user:lambda:account}))
        worker=self.enterContext(patch.object(chat,'send',side_effect=lambda payload:
            dict(answer='local result',sources=[],last=[],student=False)))
        body=dict(destination='Japan',question='Which documents?')
        url=ROOT+'chat'
        sid=client.post(url,json=body).json()['session_id']
        body['session_id']=sid
        account=b
        other=client.post(url,json=body)
        missing=client.post(url,json=dict(body,session_id=uuid4().hex))
        self.assertEqual(other.status_code,404)
        self.assertEqual(other.json(),missing.json())
        self.assertFalse(client.post(url+'/clear',json={'session_id':sid}).json()['cleared'])
        self.assertEqual(worker.call_count,1)
        account=a
        self.assertEqual(client.post(url,json=body).json()['turns_retained'],2)
        self.assertTrue(client.post(url+'/clear',json={'session_id':sid}).json()['cleared'])
