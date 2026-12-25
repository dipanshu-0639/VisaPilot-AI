from pathlib import Path
import tempfile
from unittest.mock import patch
import unittest
from backend.api import scan
from fastapi import HTTPException
import subprocess


class ScanProgress(unittest.TestCase):
    def test_timeout_marker(self):
        def stall(cmd,**kw):
            Path(cmd[-1]).with_suffix('.stage').write_text('imports\npage_ocr\n')
            self.assertEqual(scan.status()['scan']['stage'],'page_ocr')
            raise subprocess.TimeoutExpired(cmd,1)
        with tempfile.TemporaryDirectory() as tmp, patch.object(scan,'ROOT',Path(tmp)),patch.object(scan,'PYTHON',Path(__file__)),patch.object(scan.subprocess,'run',stall):
            folder=Path(tmp)/'backend/services'
            folder.mkdir(parents=True)
            for name in scan.MODULES: (folder/(name+'.py')).touch()
            with self.assertRaises(HTTPException) as e:
                scan.recognize(Path(tmp)/'image.png')
            self.assertEqual(e.exception.status_code,504)
            self.assertIn('page_ocr',e.exception.detail)
            self.assertEqual(scan.status()['scan']['state'],'timeout')

    def test_shutdown(self):
        def stall(cmd,**kw):
            Path(cmd[-1]).with_suffix('.stage').write_text('result_ready\n')
            Path(cmd[-1]).write_text('{"given_name":"TEST"}')
            raise subprocess.TimeoutExpired(cmd,1)
        with tempfile.TemporaryDirectory() as tmp, patch.object(scan,'status',return_value={'configured':True}),patch.object(scan.subprocess,'run',stall):
            self.assertEqual(scan.recognize(Path(tmp)/'image.png')['given_name'],'TEST')

    def test_resize(self):
        data=scan.BytesIO()
        scan.Image.new('RGB',(3000,600)).save(data,'JPEG')
        def fake(path):
            with scan.Image.open(path) as im:
                self.assertEqual(im.size,(2400,480))
            return {'surname':'TEST'}
        with patch.dict(scan.os.environ,VISAPILOT_OCR_MAX_SIDE='2400'),patch.object(scan,'recognize',fake):
            scan.process(data.getvalue())
