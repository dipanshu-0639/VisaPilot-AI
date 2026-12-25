from datetime import date
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import pymupdf
from backend.services.document_verification import verify
from backend.services.document_classifier import classify
from backend.services.document_extractor import extract_text

EXAMPLES = Path(__file__).resolve().parents[1] / "examples" / "phase4"


class DocumentTests(unittest.TestCase):
    def setUp(self):
        # Isolate the four sample PDFs from other files in the demo directory.
        import shutil
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.folder = Path(temp.name)
        for name in ("01.pdf", "02.pdf", "03.pdf", "04.pdf"):
            shutil.copyfile(EXAMPLES / name, self.folder / name)

    def run_check(self, dest="Japan", folder=None, review=False):
        if folder is None:
            folder = self.folder
        passport = dict(given_name="Tara", surname="Sample", nationality="INDIAN",
                        date_of_expiry="2033-12-31", mrz_valid=True, requires_manual_review=review)
        return verify(passport, dest, "2027-03-15", "2027-03-25", folder, today=date(2026,12,18))

    def test_japan(self):
        out = self.run_check()
        self.assertEqual(out["candidate_documents"], ["financial_or_alternative_evidence",
                                                       "itinerary", "passport"])
        self.assertEqual(out["files"][2]["flags"], ["name_mismatch"])
        self.assertEqual(out["files"][3]["flags"], ["return_mismatch"])

    def test_other_routes(self):
        for country in ["Thailand", "UAE", "Singapore"]:
            self.assertEqual(self.run_check(country)["candidate_documents"], ["passport"])

    def test_review(self):
        self.assertEqual(self.run_check(review=True)["candidate_documents"], [])

    def test_broken_file(self):
        with tempfile.TemporaryDirectory() as folder:
            (Path(folder) / "bad.pdf").write_bytes(b"not a pdf")
            self.assertEqual(self.run_check(folder=folder)["files"][0]["type"], "unreadable")

    def test_classifier(self):
        self.assertEqual(classify("Passport Surname Nationality"), "passport")
        self.assertEqual(classify("Booking"), "unknown")
        self.assertEqual(classify("Bank statement balance Hotel check-in"), "ambiguous")

    def test_scan_dispatch(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "blank.pdf"
            with pymupdf.open() as doc:
                doc.new_page()
                doc.save(str(path))
            with patch("backend.services.document_extractor.read_scan", return_value="scan result"):
                self.assertEqual(extract_text(path), "scan result")
