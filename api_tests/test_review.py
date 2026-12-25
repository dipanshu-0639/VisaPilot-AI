import asyncio
import io
import unittest
from unittest.mock import patch
import subprocess
import httpx
from PIL import Image
from backend.api import review
from backend.api.main import app


def post(path,files,**fields):
    async def send():
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app),base_url='http://localhost') as c:
            return await c.post('/api/v1/'+path,files=files,data=fields)
    return asyncio.run(send())


def image():
    data=io.BytesIO()
    Image.new('RGB',(420,520),'white').save(data,'PNG')
    return data.getvalue()


def docs():
    return [('files',('same.pdf',(review.scan.ROOT/'examples/phase4'/f'{n:02}.pdf').read_bytes(),'application/pdf')) for n in range(1,5)]


params=dict(destination='Japan',full_name='Tara Sample',arrival='2027-03-15',departure='2027-03-25')


from signed_in import SignedIn


class ReviewTests(SignedIn, unittest.TestCase):
    def test_classify(self):
        r=post('documents/classify',docs())
        self.assertEqual(r.status_code,200,r.text)
        self.assertEqual([f['type'] for f in r.json()['files']],['bank_statement','itinerary','hotel_booking','flight_ticket'])
        self.assertNotIn('12345',r.text)
        self.assertNotIn('same.pdf',r.text)

    def test_verify(self):
        r=post('documents/verify',docs(),**params)
        self.assertEqual(r.status_code,200,r.text)
        self.assertEqual([f['flags'] for f in r.json()['files']],[[],[],['name_mismatch'],['return_mismatch']])
        self.assertEqual(r.json()['candidate_documents'],['financial_or_alternative_evidence','itinerary'])
        self.assertTrue(r.json()['requires_manual_review'])
        self.assertNotIn('Tara',r.text)
        self.assertEqual(r.headers['cache-control'],'no-store')

    def test_blank_photo(self):
        r=post('photo/validate',{'file':('../test.png',image())},destination='Japan')
        self.assertEqual(r.status_code,200,r.text)
        self.assertEqual(r.json()['metrics']['faces_detected'],0)
        self.assertIn('face_count',r.json()['suggestions'])
        self.assertEqual(r.json()['metrics']['pixels'],[420,520])

    def test_country(self):
        r=post('photo/validate',{'file':('test.png',image())},destination='Unknown')
        self.assertEqual(r.status_code,422)

    def test_invalid_dates(self):
        r=post('documents/verify',docs(),**dict(params,departure='2027-03-01'))
        self.assertEqual(r.status_code,422)

    def test_missing_name(self):
        r=post('documents/verify',docs(),**dict(params,full_name=''))
        self.assertEqual(r.status_code,422)

    def test_invalid_photo(self):
        self.assertEqual(post('photo/validate',{'file':('photo.png',b'wrong')},destination='UAE').status_code,415)

    def test_broken_pdf(self):
        r=post('documents/classify',[('files',('bad.pdf',b'%PDF-invalid'))])
        self.assertEqual(r.json()['files'][0]['type'],'unreadable')

    def test_too_many(self):
        self.assertEqual(post('documents/classify',docs()*2).status_code,400)

    def test_size_limit(self):
        with patch.object(review,'MAX_FILE',10):
            self.assertEqual(post('documents/classify',docs()).status_code,413)

    def test_slot(self):
        with review.scan.SLOT:
            self.assertEqual(post('documents/classify',docs()).status_code,429)

    def test_worker_timeout(self):
        paths=[]
        def stall(cmd,**kw):
            paths.append(review.Path(cmd[-1]))
            raise subprocess.TimeoutExpired(cmd,1)
        with patch.object(review.subprocess,'run',stall):
            r=post('documents/classify',docs())
            self.assertEqual(r.status_code,504)
            self.assertFalse(paths[0].exists())
