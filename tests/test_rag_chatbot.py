import json
import unittest
from unittest.mock import patch
from backend.services.visa_rag import keyword as bot


class ChatTests(unittest.TestCase):
    def test_profiles(self):
        for country in bot.COUNTRIES:
            self.assertIn("Planning checklist",bot.answer(country,"Which documents do I need?"))
            self.assertIn("https://",bot.answer(country,"photo size"))

    def test_passport(self):
        self.assertIn("months: 6",bot.answer("Singapore","passport validity"))

    def test_no_country_mix(self):
        self.assertIn("mismatch",bot.answer("Japan","Thailand visa"))

    def test_unknown(self):
        self.assertIn("Outside",bot.answer("UAE","visa fee"))

    @patch.object(bot.request,"urlopen")
    def test_local_report(self,send):
        report=dict(destination="Japan",preparedness_points=45,breakdown={},actions=["name mismatch"])
        self.assertIn("45/100",bot.answer("Japan","Why is my score 45?", "secret", report))
        send.assert_not_called()

    @patch.object(bot.request,"urlopen")
    def test_summary(self,send):
        send.return_value.__enter__.return_value.read.return_value=json.dumps({
            "status":"completed","steps":[{"type":"model_output","content":[{"type":"text","text":"Summary here"}]}]})
        out=bot.answer("Japan","documents for PERSONXYZ","secret",{"private":"TESTPRIVATE"})
        self.assertIn("Summary here",out)
        payload=send.call_args.args[0].data.decode()
        for private in ("PERSONXYZ","TESTPRIVATE","secret"):
            self.assertNotIn(private,payload)
        self.assertFalse(json.loads(payload)["store"])

    @patch.object(bot.request,"urlopen",side_effect=TimeoutError)
    def test_fallback(self,send):
        self.assertIn("local notes only",bot.answer("Thailand","stay","secret"))
