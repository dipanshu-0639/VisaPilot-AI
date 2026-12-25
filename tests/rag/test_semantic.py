import os
import unittest
from backend.services.visa_rag.retrieval import Agent, Store, load

@unittest.skipUnless(os.getenv("TEST_MINILM")=="1","Optional MiniLM download")
class SemanticTest(unittest.TestCase):
    def test_mini(self):
        store=Store(load("singapore"),semantic=True)
        self.assertIsNotNone(store.encoder.model)
        bot=Agent("singapore",store)
        self.assertIn("6 months",bot.answer("How much time must remain before my travel document runs out?"))
        self.assertIn("photo guidelines",bot.answer("What dimensions should the portrait be?"))
        self.assertEqual(store.search("picture dimensions and photograph guidelines",[])[0].metadata["topic"],"photo")
