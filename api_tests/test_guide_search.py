import unittest
import test_saved as saved
from backend.services.guide_search import search
from backend.api import chat

class ExpandedGuide(unittest.TestCase):
    setUp=saved.SavedTests.setUp

    def test_sponsorship_thread(self):
        sid=None
        for q,expected in [
            ("student visa?", "Student’s Pass"),
            ("ICA-listed IHL","Higher Learning"),
            ("Is there is sponsorship valid while applying for any type of visa","No single"),
            ("Employer sponsorship?", "Employment Pass"),
            ("how much?", "S$105"),
            ("what about processing time?", "10 business days"),
            ("repeat that", "10 business days"),
            ("minimum salary?", "verified evidence"),
            ("tourist visa fees?", "sample")]:
            r=saved.client.post(saved.URL,json=dict(question=q,destination="Singapore",session_id=sid)).json()
            sid=r["session_id"]
            self.assertIn(expected,r["answer"])
        self.assertEqual(self.worker.call_count,1)
        self.assertEqual(self.worker.call_args.args[0]["last"],[])

    def test_retrieval(self):
        for country,q,expected in [
            ("Japan","Can I study without a COE?","guarantee"),
            ("Japan","Work visa documents","photograph"),
            ("Singapore","layover with luggage","airside"),
            ("Singapore","speaker at workshop","Miscellaneous"),
            ("Singapore","attending a conference","notification"),
            ("UAE","can my parents sponsor my student visa?","parent"),
            ("UAE","transit visa","96"),
            ("Thailand","I want to study","ED")]:
            r,_=search(country,q,[])
            self.assertIn(expected,r["answer"],q)
            self.assertTrue(r["sources"])
            self.assertIn("[S1]",r["answer"])

    def test_no_raw_prompt(self):
        self.worker.side_effect=None
        self.worker.return_value={"summary":"Check your airline’s transfer arrangements [S1]"}
        body=chat.Question(destination="Singapore",question="Layover luggage demo@example.org",gemini=True)
        r=chat.generate_reply(body,[],False)
        self.assertEqual(r["provider"],"gemini")
        self.assertNotIn("example",str(self.worker.call_args))
        self.assertNotIn("question",self.worker.call_args.args[0])
        self.worker.return_value={}
        self.assertTrue(chat.generate_reply(body,[],False)["fallback"])

    def test_switch_and_limits(self):
        state=["purpose:ep","apply"]
        a,_=search("Singapore","sponsorship for any type of visa",state)
        self.assertEqual(len(a["sources"]),3)
        b,_=search("Singapore","Japan student visa",state)
        self.assertFalse(b["sources"])
        c,_=search("Singapore","Can I get a refund?",state)
        self.assertIn("verified evidence",c["answer"])
        self.assertNotIn("105",c["answer"])
