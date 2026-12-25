from datetime import date, timedelta
import unittest
from unittest.mock import patch
from fastapi import HTTPException
from backend.api import planning
from backend.services.document_classifier import classify, check_fields


class DashboardTests(unittest.TestCase):
    def setUp(self):
        start=date.today()+timedelta(days=15)
        self.params=dict(destination="Japan",arrival=start.isoformat(),
                         departure=(start+timedelta(days=3)).isoformat(), mode="sample")
        self.uploads=dict(passport=[],photo=[],files=[])

    def test_results(self):
        self.uploads["files"]=[b"1",b"2"]
        result=dict(files=[dict(type="bank_statement",flags=[],text="sensitive"),
                           dict(type="flight_ticket",flags=["return_mismatch"])],
                    candidate_documents=["financial_or_alternative_evidence"])
        with patch.object(planning.review,"run",return_value=result):
            report,kinds=planning.score(self.params,self.uploads,linked=True)
        self.assertEqual(kinds,["bank_statement","flight_ticket"])
        self.assertEqual(report["document_results"][1]["index"],2)
        self.assertNotIn("sensitive",str(report))
        self.assertFalse(report["document_results"][0]["flags"])

    def test_photo_failure(self):
        self.uploads["photo"]=[b"photo"]
        with patch.object(planning.review,"run",side_effect=HTTPException(502,"worker failed")):
            report,_=planning.score(self.params,self.uploads,linked=True)
        self.assertEqual(report["photo_screen"],"unavailable")
        self.assertEqual(report["breakdown"]["photo"]["points"],0)
        self.assertTrue(report["photo_hints"])

    def test_employee_name(self):
        text="Employment letter\nEmployee name: Alex Sample\nPosition: Engineer"
        self.assertEqual(classify(text),"employment_letter")
        self.assertIn("name_mismatch",check_fields(text,classify(text),{"given_name":"Tara Sample"},"",""))
