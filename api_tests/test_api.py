import unittest
from datetime import date,timedelta
import pymupdf
import asyncio
import httpx
from backend.api.main import app,COUNTRIES

class Client:
    async def request(self, method, path, **kwargs):
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app),
                                     base_url="http://localhost") as session:
            return await session.request(method,path,**kwargs)

    def get(self,path,**kwargs):
        return asyncio.run(self.request("GET",path,**kwargs))

    def post(self,path,**kwargs):
        return asyncio.run(self.request("POST",path,**kwargs))


client=Client()
url='/api/v1/'
start=date.today()+timedelta(days=60)
trip=dict(destination='Japan',arrival=start.isoformat(),departure=(start+timedelta(days=10)).isoformat(),
          passport_expiry=(start+timedelta(days=800)).isoformat(),documents=['passport'])


from signed_in import SignedIn


class ApiTests(SignedIn, unittest.TestCase):
    def test_health(self):
        self.assertEqual(client.get(url+'health').json()['status'],'ok')

    def test_docs(self):
        self.assertEqual(client.get('/docs').status_code,200)
        self.assertEqual(len(client.get('/openapi.json').json()['paths']),36)

    def test_countries(self):
        self.assertEqual([c['destination'] for c in client.get(url+'countries').json()],list(COUNTRIES))

    def test_rules(self):
        for country in COUNTRIES:
            self.assertIn('passport',client.get(url+'rules/'+country).json()['checklist'])

    def test_planning(self):
        for country in COUNTRIES:
            r=client.post(url+'visa/check',json=dict(trip,destination=country))
            self.assertEqual(r.status_code,200,r.text)
            self.assertEqual(r.json()['days_inclusive'],11)
            self.assertTrue(r.json()['requires_manual_review'])
            self.assertNotIn('passport',r.json()['missing_documents'])
            self.assertEqual(r.headers['cache-control'],'no-store')

    def test_invalid(self):
        for params in [dict(destination='Mars'),dict(documents=['wrong']),dict(passport_number='example'),
                       dict(departure=date.today().isoformat())]:
            self.assertEqual(client.post(url+'visa/check',json=dict(trip,**params)).status_code,422)

    def test_expiry(self):
        r=client.post(url+'visa/check',json=dict(trip,passport_expiry=start.isoformat()))
        self.assertTrue(r.json()['issues'])

    def test_readiness(self):
        for country in COUNTRIES:
            r=client.get(url+'demo/readiness/'+country)
            self.assertEqual(r.status_code,200,r.text)
            self.assertTrue(r.json()['demo'])
            if country=='Japan':
                self.assertEqual(r.json()['result']['preparedness_points'],65)

    def test_pdf(self):
        for country,count in zip(COUNTRIES,[2,4,2,2]):
            with self.subTest(country=country):
                response=client.get(url+'demo/forms/'+country)
                self.assertEqual(response.status_code,200)
                self.assertEqual(response.headers['content-type'],'application/pdf')
                with pymupdf.open(stream=response.content,filetype='pdf') as doc:
                    self.assertEqual(len(doc),count)
                    self.assertIn('DEMO',doc[0].get_text())

    def test_host(self):
        self.assertEqual(client.get(url+'health',headers={'host':'untrusted.example'}).status_code,400)
