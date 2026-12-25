import unittest
import test_saved as saved
from backend.services.purpose_guide import route
from test_api import client


class PurposeTests(unittest.TestCase):
    setUp = saved.SavedTests.setUp

    def send(self, question, sid=None, url=saved.URL):
        r = client.post(url,json=dict(destination="Singapore",question=question,session_id=sid,gemini=True))
        self.assertEqual(r.status_code,200,r.text)
        return r.json()

    def test_temporary(self):
        url="/api/v1/chat"
        a=self.send("Is there is any student visa ?",url=url)
        self.assertIn("Student’s Pass",a["answer"])
        self.assertIn("ICA-listed IHL",self.send("what",a["session_id"],url)["suggestions"])
        for call in self.worker.call_args_list:
            self.assertTrue(call.args[0]["guide"])
            self.assertNotIn("question",call.args[0])

    def test_saved(self):
        sid=self.send("Is there any student visa to go to singapore?")["session_id"]
        self.assertNotIn("S$45",self.send("fees?",sid)["answer"])
        self.send("ICA-listed IHL",sid)
        path=saved.URL+"/"+sid
        self.assertEqual(saved.call("PATCH",path,json={"title":"Study plans"}).status_code,200)
        self.assertEqual(client.get(saved.URL).json()[0]["title"],"Study plans")
        self.assertIn("S$45",self.send("How much?",sid)["answer"])
        self.assertIn("passport",self.send("Which documents?",sid)["answer"])
        self.assertIn("two weeks",self.send("How long?",sid)["answer"])
        self.assertEqual(len(client.get(path).json()["turns"]),6)
        for call in self.worker.call_args_list:
            self.assertTrue(call.args[0]["guide"])
            self.assertNotIn("question",call.args[0])
        self.send("Tourist visa fees?",sid)
        self.assertEqual(self.worker.call_args.args[0]["last"],[])

    def test_private(self):
        a=self.send("Private school")
        self.assertIn("EduTrust",a["answer"])
        b=self.send("When should I apply?",a["session_id"])
        self.assertIn("PEI",b["answer"])
        self.assertIn("approved-private",b["sources"][0]["url"])

    def test_title_validation_and_ownership(self):
        path=saved.URL+"/"+self.send("Work visa?")["session_id"]
        for title in [" ", "x"*61, "a\x00b"]:
            self.assertEqual(saved.call("PATCH",path,json={"title":title}).status_code,422)
        self.owner=self.b
        self.assertEqual(saved.call("PATCH",path,json={"title":"test"}).status_code,404)

    def test_routes(self):
        for country in ["Singapore","UAE","Japan","Thailand"]:
            for q in ["Student visa?", "Business visit?", "Transit visa?", "Work visa?"]:
                r=route(country,q,[])
                self.assertIn("[S1]",r["answer"])
                self.assertTrue(r["sources"][0]["url"].startswith("https://"))
        self.assertFalse(route("Japan","student visa in Singapore?",[])["sources"])
        self.assertIsNone(route("Japan","I am a college student. What documents do I need?",[]))
