import tempfile
from pathlib import Path
import shutil
import unittest
import pymupdf
from langchain_core.runnables import RunnableLambda
from backend.services.visa_rag.retrieval import Agent, Store, load, ROOT, COUNTRIES, build_model


class RagTests(unittest.TestCase):
    def setUp(self):
        self.store=Store(load("japan"))

    def test_profiles(self):
        for country in COUNTRIES:
            a=Agent(country,Store(load(country)))
            self.assertIn("Planning checklist",a.answer("what documents?"))
            self.assertIn("photo guidelines",a.answer("photo size?"))
            self.assertIn("Passport validity",a.answer("How much time must remain before my travel document runs out?"))

    def test_country(self):
        self.assertIn("mismatch",Agent("japan",self.store).answer("Thai documents"))

    def test_unsupported(self):
        self.assertIn("Outside",Agent("japan",self.store).answer("visa fees?"))

    def test_local_report(self):
        spy=[]
        report=dict(destination="Japan",preparedness_points=45,breakdown={},actions=["test"])
        a=Agent("japan",self.store,RunnableLambda(spy.append),report)
        self.assertIn("45/100",a.answer("Why is my score low?"))
        self.assertFalse(spy)

    def test_api_fallback(self):
        calls=[]
        def offline(prompt):
            calls.append(prompt)
            raise RuntimeError("503 secret")
        a=Agent("japan",self.store,RunnableLambda(offline))
        result=a.answer("photo rules")
        self.assertIn("503",result)
        self.assertNotIn("secret",result)
        self.assertIn("Planning checklist",a.answer("documents"))
        self.assertEqual(len(calls),1)

    def test_prompt(self):
        calls=[]
        def fake(prompt):
            calls.append(prompt.to_string())
            return "Answer [S1]"
        a=Agent("japan",self.store,RunnableLambda(fake))
        self.assertIn("Gemini summary",a.answer("privateXYZ documents?"))
        self.assertNotIn("privateXYZ",calls[0])
        self.assertIn("Planning checklist",calls[0])
        self.assertIn("Planning checklist",a.answer("those again"))

    def test_pdf(self):
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)
            for sub in ["visa_rules","photo_rules"]:
                shutil.copytree(ROOT/"data"/sub,path/"data"/sub)
            kb=path/"data"/"knowledge_base"/"japan"
            kb.mkdir(parents=True)
            with pymupdf.open() as pdf:
                pdf.new_page().insert_text((50,60),"Example documents attestation ZZZTEST")
                pdf.save(str(kb/"sample.pdf"))
            (kb/"note.txt").write_text("Example public bulletin. "*100)
            docs=load("japan",path)
            self.assertGreater(len(docs),7)
            calls=[]
            a=Agent("japan",Store(docs),RunnableLambda(lambda x: calls.append(str(x)) or "Test"))
            self.assertIn("sample.pdf p.1",a.answer("attestation documents"))
            self.assertNotIn("ZZZTEST",calls[0])

    def test_client(self):
        self.assertIsNotNone(build_model("fake-test-key","gemini-4-hydrogen"))
