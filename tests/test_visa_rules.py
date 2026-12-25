import unittest
from datetime import date
from backend.services.visa_rules_engine import evaluate, add_months


class VisaTests(unittest.TestCase):
    def check_trip(self, dest, end="2027-03-10", **kwargs):
        data = dict(nationality="INDIAN", country_code="IND", date_of_expiry="2027-09-01",
                    mrz_valid=True, requires_manual_review=False)
        data.update(kwargs)
        return evaluate(data, dest, "2027-03-01", end, today=date(2026,12,18))

    def test_thai_boundary(self):
        self.assertFalse(self.check_trip("TH", "2027-03-30")["issues"])
        self.assertTrue(self.check_trip("Thailand", "2027-03-31")["issues"])

    def test_uae(self):
        self.assertEqual(self.check_trip("UAE", "2027-03-31")["duration_limit_to_check"], 60)
        self.assertTrue(self.check_trip("Dubai", "2027-05-01")["issues"])

    def test_singapore(self):
        self.assertIsNone(self.check_trip("Singapore")["duration_limit_to_check"])
        self.assertTrue(self.check_trip("SG", date_of_expiry="2027-08-31")["issues"])
        self.assertFalse(self.check_trip("SG")["issues"])

    def test_japan(self):
        self.assertFalse(self.check_trip("JP", "2027-05-29")["issues"])
        self.assertTrue(self.check_trip("Japan", "2027-05-30")["issues"])

    def test_rejections(self):
        for dest, end in [("UK", "2027-03-05"), ("JP", "2027-02-28")]:
            with self.assertRaises(ValueError):
                self.check_trip(dest, end)
        with self.assertRaises(ValueError):
            self.check_trip("JP", nationality="USA")

    def test_missing_and_review(self):
        out = self.check_trip("JP", date_of_expiry=None, mrz_valid=False)
        self.assertTrue(out["issues"])
        self.assertIn("passport", out["missing_documents"])
        self.assertIn("MRZ", out["review"][-1])

    def test_calendar(self):
        self.assertEqual(add_months(date(2027,8,31),6),date(2028,2,29))
