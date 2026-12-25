import unittest
from backend.services import visa_chat as v
from langchain_core.runnables import RunnableLambda


class FinancialGuidance(unittest.TestCase):
    def setUp(self):
        self.calls = []
        def unsafe_summary(prompt):
            self.calls.append(prompt)
            return "No fixed minimum balance is required [S1]"
        self.chat = v.Guide("japan",v.base.Store(v.guides("japan")),RunnableLambda(unsafe_summary))

    def test_bank_threshold(self):
        response = self.chat.answer("What minimum bank balance is required?")
        self.assertIn("does not specify a minimum bank balance",response)
        self.assertIn("Tourism-Visa.pdf",response)
        self.assertFalse(self.calls)

    def test_student_context(self):
        self.chat.answer("I am a college student. What financial documents do I need for a Japan tourist visa?")
        self.chat.answer("What are the visa fees and processing time?")
        self.chat.answer("Is travel medical insurance required?")
        self.calls.clear()
        reply = self.chat.answer("Can I submit a bank statement instead of an income tax return?")
        self.assertIn("spousal consent",reply)
        self.assertIn("last six months",reply)
        self.assertFalse(self.calls)
        self.chat.answer("/reset")
        self.assertNotIn("spousal consent", self.chat.answer("bank statement"))
