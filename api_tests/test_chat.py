import asyncio
import unittest
from unittest.mock import patch
import httpx
from backend.api import chat
from backend.api.main import app

def call(path='',data=None):
    async def go():
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app),base_url='http://localhost') as client:
            url='/api/v1/chat'+path
            if data is None: return await client.get(url)
            return await client.post(url,json=data)
    return asyncio.run(go())


def ask(question='What documents do I need?',destination='Japan',**options):
    return call(data=dict(question=question,destination=destination,**options))


from signed_in import SignedIn


class ChatTests(SignedIn, unittest.TestCase):
    @classmethod
    def tearDownClass(cls):
        chat.stop()

    def setUp(self):
        chat.SESSIONS.clear()

    def test_status(self):
        r=call('/status')
        self.assertTrue(r.json()['rag_imported'])
        self.assertFalse(r.json()['gemini_connection_tested'])
        self.assertEqual(r.headers['cache-control'],'no-store')

    def test_countries(self):
        for dest in ('Japan','UAE','Singapore','Thailand'):
            with self.subTest(destination=dest):
                r=ask('What is the tourist visa route?',dest)
                self.assertEqual(r.status_code,200,r.text)
                d=r.json()
                self.assertEqual(d['provider'],'local')
                self.assertIn('FAISS',d['retrieval'])
                self.assertTrue(d['sources'],d)
                for s in d['sources']:
                    self.assertTrue(s['url'].startswith('https://'))
                    for marker in s['ids']: self.assertIn(marker,d['answer'])

    def test_followup(self):
        one=ask('What are the visa fees?').json()
        two=ask('Repeat that',session_id=one['session_id']).json()
        self.assertEqual(two['sources'],one['sources'])
        self.assertEqual(two['history'][0]['answer'],one['answer'])
        self.assertEqual(two['turns_retained'],2)

    def test_student(self):
        one=ask('I am a college student. What documents do I need?').json()
        two=ask('What financial evidence is accepted?',session_id=one['session_id']).json()
        self.assertIn('Student:',two['answer'])

    def test_country_lock(self):
        sid=ask().json()['session_id']
        self.assertEqual(ask(destination='Thailand',session_id=sid).status_code,409)

    def test_clear(self):
        a,b=ask().json()['session_id'],ask().json()['session_id']
        self.assertTrue(call('/clear',dict(session_id=a)).json()['cleared'])
        self.assertEqual(ask(session_id=a).status_code,404)
        self.assertEqual(ask(session_id=b).status_code,200)

    def test_expiry(self):
        sid=ask().json()['session_id']
        chat.SESSIONS[sid]['used']-=chat.TTL+1
        self.assertEqual(ask(session_id=sid).status_code,404)

    def test_limit(self):
        with patch.object(chat,'MAX_TURNS',2):
            sid=ask().json()['session_id']
            ask(session_id=sid)
            self.assertEqual(ask(session_id=sid).json()['turns_retained'],2)

    def test_secret_input(self):
        r=ask(api_key='private-example')
        self.assertEqual(r.status_code,422)
        self.assertNotIn('private-example',r.text)

    def test_invalid(self):
        self.assertEqual(ask('  ').status_code,422)
        self.assertEqual(ask('x'*601).status_code,422)
        self.assertEqual(ask(destination='Other').status_code,422)

    def test_retry(self):
        original=chat.send
        def fail_once(payload):
            if payload['gemini']: raise chat.HTTPException(504,'simulated timeout')
            return original(payload)
        with patch.object(chat,'send',fail_once):
            response=ask(gemini=True).json()
            self.assertEqual(response['provider'],'local')
            self.assertTrue(response['fallback'])

    def test_busy(self):
        with chat.LOCK: self.assertEqual(ask().status_code,429)

    def test_mismatch(self):
        r=ask('What are the fees for Singapore?').json()
        self.assertIn('mismatch',r['answer'])
        self.assertEqual(r['sources'],[])
