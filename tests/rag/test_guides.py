import unittest
from langchain_core.runnables import RunnableLambda
from backend.services import visa_chat as v


class GuideTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.stores={c:v.base.Store(v.guides(c)) for c in v.base.COUNTRIES}

    def chat(self,c="japan",fn=None):
        return v.Guide(c,self.stores[c],RunnableLambda(fn) if fn else None)

    def test_all_sources(self):
        self.assertEqual(sum(len([d for d in s.docs if d.metadata["cloud"]]) for s in self.stores.values()),47)
        for c,store in self.stores.items():
            for d in store.docs:
                if d.metadata["cloud"]:
                    self.assertEqual(d.metadata["country"],c)
                    self.assertTrue(d.metadata["source"][0].startswith("https://"))

    def test_fees(self):
        for c,value in zip(v.base.COUNTRIES,["INR 500","2,100","3,000","AED 200"]):
            self.assertIn(value,self.chat(c).answer("What are the visa fees?"))

    def test_times(self):
        for c,value in zip(v.base.COUNTRIES,["five working","3 to 5","14 working","48 hours"]):
            self.assertIn(value,self.chat(c).answer("How long does processing take?"))

    def test_student(self):
        text=self.chat().answer("Which financial documents are required as a university student?")
        self.assertIn("parental",text)
        self.assertEqual(text.count("Tourism-Visa.pdf"),1)
        self.assertIn("Outside",self.chat().answer("student visa fees"))

    def test_conflicting_sources(self):
        for c,q in (("japan","Photo size?"),("thailand","How much cash?")):
            out=self.chat(c,lambda _:self.fail()).answer(q)
            self.assertIn("Conflicting",out)
            self.assertGreaterEqual(out.count("https://"),2)

    def test_arrival(self):
        self.assertIn("SG Arrival",self.chat("singapore").answer("SGAC"))
        self.assertIn("Digital Arrival",self.chat("thailand").answer("TDAC"))
        self.assertIn("14-day",self.chat("uae").answer("Can I get a visa on arrival?"))

    def test_scope(self):
        self.assertIn("mismatch",self.chat().answer("Dubai visa"))
        self.assertIn("Outside",self.chat().answer("What is the insurance cost?"))

    def test_privacy_and_citations(self):
        prompts=[]
        bot=self.chat(fn=lambda x:prompts.append(str(x)) or "**Test** [S1]")
        self.assertIn("Gemini summary",bot.answer("visa cost for XXPRIVATE"))
        self.assertNotIn("XXPRIVATE",prompts[0])
        self.assertNotIn("**",bot.answer("fees"))
        self.assertIn("Local notes",self.chat(fn=lambda x:"Wrong [S5]").answer("fees"))
        self.assertIn("Phase 6",bot.answer("my score?"))
        self.assertEqual(len(prompts),2)

    def test_outage(self):
        def broken(prompt):
            raise RuntimeError("503")
        bot=self.chat(fn=broken)
        self.assertIn("503",bot.answer("visa fees"))
        self.assertIn("cooling down",bot.answer("passport expiry"))
