import asyncio
import io
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import httpx
from PIL import Image
from backend.api import scan
from backend.api.main import app

PREFIX='/api/v1/passport/'
sample=dict(given_name='DEMO',surname='EXAMPLE',passport_number='TEST00001',mrz_valid=True,
            date_of_birth='2001-01-01',date_of_expiry='2033-12-31',nationality='INDIAN',
            requires_manual_review=False,address='private marker',mother_name='secret')


def picture(fmt='PNG'):
    out=io.BytesIO()
    Image.new('RGB',(160,90),'white').save(out,format=fmt)
    return out.getvalue()


def upload(blob,headers=None):
    async def send():
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app),base_url='http://127.0.0.1:8000') as client:
            return await client.post(PREFIX+'scan',files={'file':('../../fake.jpg',blob,'image/jpeg')},headers=headers)
    return asyncio.run(send())


from signed_in import SignedIn


class ScanTests(SignedIn, unittest.TestCase):
    def test_status(self):
        self.assertIn('missing',scan.status())
        self.assertIn(PREFIX+'status',app.openapi()['paths'])

    def test_success(self):
        seen=[]
        def fake(p):
            self.assertTrue(p.is_file())
            self.assertEqual(p.name,'input.png')
            seen.append(p)
            return sample
        with patch.object(scan,'recognize',fake):
            for fmt in ('JPEG','PNG','WEBP'):
                r=upload(picture(fmt),{'origin':'http://127.0.0.1:8000'})
                self.assertEqual(r.status_code,200,r.text)
                self.assertEqual(r.json()['fields']['surname'],'EXAMPLE')
                self.assertNotIn('private marker',r.text)
                self.assertNotIn('secret',r.text)
                self.assertTrue(r.json()['requires_manual_review'])
                self.assertEqual(r.headers['cache-control'],'no-store')
                self.assertFalse(seen[-1].parent.exists())

    def test_invalid(self):
        with patch.object(scan,'recognize') as mock:
            self.assertEqual(upload(b'fake').status_code,415)
            self.assertEqual(upload(b'').status_code,422)
            self.assertEqual(upload(picture('GIF')).status_code,415)
            mock.assert_not_called()

    def test_limit(self):
        with patch.object(scan,'LIMIT',20):
            self.assertEqual(upload(picture()).status_code,413)

    def test_wrong_origin(self):
        self.assertEqual(upload(picture(),{'origin':'http://other.example'}).status_code,403)

    def test_incomplete(self):
        with patch.object(scan,'recognize',return_value={'surname':'EXAMPLE'}):
            result=upload(picture()).json()
            self.assertIn('mrz_unverified',result['flags'])
            self.assertIn('passport_number',result['missing_core_fields'])

    def test_no_fields(self):
        with patch.object(scan,'recognize',return_value={}):
            self.assertEqual(upload(picture()).status_code,422)

    def test_timeout_cleanup(self):
        paths=[]
        def timeout(args,**kwargs):
            paths.append(Path(args[-1]))
            paths[-1].write_text('secret')
            raise subprocess.TimeoutExpired('test',180)
        with patch.object(scan,'status',return_value={'configured':True}), patch.object(scan.subprocess,'run',timeout):
            r=upload(picture())
            self.assertEqual(r.status_code,504)
            self.assertFalse(paths[0].parent.exists())

    def test_not_configured(self):
        with patch.object(scan,'status',return_value={'configured':False}):
            self.assertEqual(upload(picture()).status_code,503)

    def test_busy(self):
        with scan.SLOT:
            self.assertEqual(upload(picture()).status_code,429)
