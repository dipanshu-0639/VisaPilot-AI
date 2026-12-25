import tempfile
import unittest
from datetime import date
from pathlib import Path
import cv2
import numpy as np
from backend.services.readiness_engine import evaluate_trip, score
from backend.services.document_verification import verify

class ReadinessTests(unittest.TestCase):
    def setUp(self):
        self.p = dict(given_name="Tara",surname="Sample",nationality="INDIAN",
                      date_of_expiry="2033-12-31",mrz_valid=True,requires_manual_review=False)
        EXAMPLES = Path(__file__).resolve().parents[1] / "examples" / "phase4"
        # Isolate the four sample PDFs from other files in the demo directory.
        import shutil
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.folder = Path(temp.name)
        for name in ("01.pdf", "02.pdf", "03.pdf", "04.pdf"):
            shutil.copyfile(EXAMPLES / name, self.folder / name)
        self.today = date(2026,12,18)

    def trip(self, country="Japan", folder=None, portrait=None):
        return evaluate_trip(self.p,country,"2027-03-15","2027-03-25",
                             folder or self.folder,portrait,self.today)

    def test_demo(self):
        r=self.trip()
        self.assertEqual(r["preparedness_points"],65)
        self.assertEqual(len(r["file_flags"]),2)
        self.assertEqual(r["photo_screen"],"not_checked")

    def test_empty(self):
        with tempfile.TemporaryDirectory() as d:
            self.assertEqual(self.trip(folder=d)["preparedness_points"],45)

    def test_expired(self):
        self.p["date_of_expiry"]="2025-01-01"
        r=self.trip()
        self.assertEqual(r["breakdown"]["passport"]["points"],0)
        self.assertEqual(r["breakdown"]["trip_checks"]["points"],0)
        self.assertIn("passport",r["outstanding"])

    def test_review(self):
        self.p["mrz_valid"]=False
        self.assertEqual(self.trip()["breakdown"]["consistency"]["points"],0)

    def test_routes(self):
        for country in ["Thailand","UAE","Singapore"]:
            r=self.trip(country)
            self.assertTrue(r["requires_manual_review"])
            self.assertLess(r["preparedness_points"],100)

    def test_blank_picture(self):
        with tempfile.TemporaryDirectory() as d:
            path=Path(d)/"blank.png"
            cv2.imencode(".png",np.full((420,420,3),255,np.uint8))[1].tofile(str(path))
            r=self.trip(portrait=path)
            self.assertEqual(r["photo_screen"],"check_flags")
            self.assertEqual(r["breakdown"]["photo"]["points"],0)

    def test_one_photo(self):
        for dest,key,remaining in [("Singapore","two_recent_colour_photos",True),("Japan","photo",False)]:
            report=verify(self.p,dest,"2027-03-15","2027-03-25",self.folder,today=self.today)
            photo=dict(status="manual_review",metrics=dict(faces_detected=1),suggestions={})
            r=score(self.p,report,photo,self.today)
            self.assertEqual(key in r["outstanding"],remaining)
            self.assertTrue(r["requires_manual_review"])
