import asyncio
from datetime import date,timedelta
from pathlib import Path
import unittest
from unittest.mock import patch
import httpx
import pymupdf
from backend.api.main import app
from backend.api import planning as p

start=max(date(2027,3,15),date.today()+timedelta(days=1))
sample=dict(destination='Japan',mode='sample',arrival=start.isoformat(),departure=(start+timedelta(days=10)).isoformat())
source={k:v for k,v in p.base.DEMO.items() if k in p.scan.TEXT}
reviewed=dict(sample,mode='reviewed',reviewed=True,fields=source)


def post(path,**kwargs):
    async def send():
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app),base_url='http://localhost') as c:
            return await c.post('/api/v1/'+path,**kwargs)
    return asyncio.run(send())


def ready(params=sample,uploads=None):
    parts=[(k,(None,v)) for k,v in params.items()]
    return post('readiness',files=parts+(uploads or []))


def docs():
    return [('files',(f.name,f.read_bytes())) for f in sorted((p.scan.ROOT/'examples/phase4').glob('0[1-4].pdf'))]


from signed_in import SignedIn


class PlanningTests(SignedIn, unittest.TestCase):
    def test_examples(self):
        r=ready(uploads=docs())
        self.assertEqual(r.status_code,200,r.text)
        self.assertEqual(r.json()['documents_checked'],4)
        if start==date(2027,3,15):
            self.assertEqual(r.json()['preparedness_points'],65)
            self.assertEqual([f['flags'] for f in r.json()['file_flags']],[['name_mismatch'],['return_mismatch']])

    def test_no_documents(self):
        self.assertEqual(ready().json()['preparedness_points'],45)

    def test_scan(self):
        fake=dict(fields=source,mrz_valid=True,missing_core_fields=[],flags=[])
        with patch.object(p.scan,'process',return_value=fake):
            r=ready(dict(sample,mode='scan'),[('passport',('test.png',b'image'))])
            self.assertEqual(r.json()['passport_source'],'image')
            self.assertNotIn(source['passport_number'],r.text)

    def test_flags(self):
        fake=dict(fields=source,mrz_valid=False,missing_core_fields=[],flags=['mrz_unverified'])
        with patch.object(p.scan,'process',return_value=fake):
            r=ready(dict(sample,mode='scan'),[('passport',('test.png',b'image'))])
            self.assertEqual(r.json()['breakdown']['passport']['points'],0)

    def test_photo(self):
        image=p.review.Image.new('RGB',(350,430),'white')
        data=p.review.BytesIO()
        image.save(data,'PNG')
        r=ready(uploads=[('photo',('blank.png',data.getvalue()))])
        self.assertEqual(r.json()['photo_screen'],'check_flags')

    def test_source_guard(self):
        self.assertEqual(ready(dict(sample,mode='scan')).status_code,422)
        self.assertEqual(ready(uploads=[('passport',('test.png',b'image'))]).status_code,422)

    def test_dates(self):
        self.assertEqual(ready(dict(sample,arrival='bad')).status_code,422)
        self.assertEqual(post('forms/generate',json=dict(sample,departure='2000-01-01')).status_code,422)

    def test_worksheets(self):
        for country in p.review.COUNTRIES:
            r=post('forms/worksheet',json=dict(sample,destination=country))
            self.assertEqual(r.status_code,200)
            with pymupdf.open(stream=r.content,filetype='pdf') as doc:
                self.assertEqual(len(doc),1)
                self.assertEqual(len(list(doc[0].widgets())),18)

    def test_forms(self):
        for country,n in zip(p.review.COUNTRIES,[2,4,2,2]):
            for data in (sample,reviewed):
                with self.subTest(country=country,mode=data['mode']):
                    r=post('forms/generate',json=dict(data,destination=country))
                    self.assertEqual(r.status_code,200)
                    self.assertEqual(r.headers['cache-control'],'no-store')
                    with pymupdf.open(stream=r.content,filetype='pdf') as doc:
                        self.assertEqual(len(doc),n)
                        self.assertEqual('DEMO DATA' in doc[0].get_text() or 'DEMO ONLY' in doc[0].get_text(),data['mode']=='sample')

    def test_no_mixing(self):
        self.assertEqual(post('forms/generate',json=dict(sample,fields=source)).status_code,422)

    def test_review_required(self):
        self.assertEqual(post('forms/generate',json=dict(reviewed,reviewed=False)).status_code,422)

    def test_declarations(self):
        self.assertEqual(post('forms/generate',json=dict(reviewed,details={'signature':'X'})).status_code,422)

    def test_expired(self):
        self.assertEqual(post('forms/generate',json=dict(reviewed,fields=dict(source,date_of_expiry='2000-01-01'))).status_code,422)

    def test_private_errors(self):
        r=post('forms/generate',json=dict(reviewed,mode='invalid'))
        self.assertEqual(r.status_code,422)
        self.assertNotIn('DEMO00000',r.text)
