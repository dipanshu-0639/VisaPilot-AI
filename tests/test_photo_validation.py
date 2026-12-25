import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
import cv2
import numpy as np
from backend.services import photo_validation as p


class PhotoTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.path = Path(temp.name)/"sample.png"
        self.image = np.full((514,400,3),255,np.uint8)
        cv2.imencode(".png",self.image)[1].tofile(str(self.path))

    def test_profiles(self):
        for name in p.COUNTRIES:
            out = p.validate_photo(self.path,name)
            self.assertEqual(out["metrics"]["faces_detected"],0)
            self.assertIn("face_count",out["suggestions"])
            self.assertTrue(out["requires_manual_review"])

    def test_sg(self):
        self.assertNotIn("dimensions",p.validate_photo(self.path,"Singapore")["suggestions"])
        self.assertIn("dimensions",p.assess(self.image[:300],{"pixels":[400,514]})["suggestions"])

    def test_print(self):
        self.assertIn("aspect",p.validate_photo(self.path,"Japan")["suggestions"])

    def test_unknown(self):
        with self.assertRaises(ValueError):
            p.validate_photo(self.path,"UK")

    def test_corrupt(self):
        self.path.write_bytes(b"broken")
        with self.assertRaises(ValueError):
            p.validate_photo(self.path,"Japan")

    def test_multiple(self):
        with patch.object(p.detector,"faces",return_value=[(0,0,50,50)]*2):
            self.assertIn("face_count",p.assess(self.image,{})["suggestions"])

    def test_lighting(self):
        with patch.object(p.detector,"faces",return_value=[(0,0,90,90)]), patch.object(p.detector,"eye_tilt",return_value=10):
            flags = p.assess(self.image*0,{})["suggestions"]
            self.assertTrue({"background","tilt","blur","position","framing","exposure"} <= flags.keys())

    def test_uncertain(self):
        with patch.object(p.detector,"faces",return_value=[(50,50,300,300)]):
            self.assertIn("eyes",p.assess(self.image,{})["suggestions"])
