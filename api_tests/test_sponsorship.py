import unittest
import test_saved as saved
from backend.services.purpose_guide import route

QUESTION="Is there is sponsership valid while applying for any type of visa"

class Sponsorship(unittest.TestCase):
    setUp=saved.SavedTests.setUp

    def test_question(self):
        for q in (QUESTION,"Is there is sponsorship valid while applying for any type of visa"):
            a=route("Singapore",q,["purpose:ihl"])
            self.assertEqual(len(a["sources"]),3)
            for option in a["suggestions"]:
                self.assertEqual(route("Singapore",option,a["last"])["category"],"Sponsorship")

    def test_saved(self):
        sid=None
        for q in ["Student visa?", "ICA-listed IHL", QUESTION, "Employer sponsorship?"]:
            r=saved.client.post(saved.URL,json=dict(question=q,destination="Singapore",session_id=sid))
            self.assertEqual(r.status_code,200)
            sid=r.json()["session_id"]
        self.assertIn("Employment Pass",r.json()["answer"])
        self.worker.assert_not_called()

    def test_study(self):
        a=route("Singapore","Can my parents sponsor my studies?",["purpose:ihl"])
        self.assertIn("financial support",a["answer"])
        self.assertIn("S$45",route("Singapore","fees?",a["last"])["answer"])

    def test_other(self):
        a=route("Japan","Sponsorship?",[])
        self.assertFalse(a["sources"])
        self.assertIsNone(route("Japan","tourist visa fees?",a["last"]))
        self.assertIn("mismatch",route("Japan","Singapore sponsorship?",[])["answer"])
