import unittest
from unittest.mock import patch
from backend.api import chat_worker as worker

class SummaryStatus(unittest.TestCase):
    def test_no_key(self):
        with patch.object(worker,'KEY',''):
            self.assertIn('GEMINI_API_KEY', worker.guide_summary({})['reason'])

    def test_cooldown(self):
        with patch.object(worker,'KEY','dummy'),patch.object(worker,'cooldown',float('inf')):
            self.assertIn('paused',worker.guide_summary({})['reason'])

    def test_redaction(self):
        for code,word in [('429','quota'),('403','access'),('404','model'),('503','service')]:
            msg=worker.safe_failure(Exception(code+" secretExample"))
            self.assertIn(word,msg.lower())
            self.assertNotIn('secretExample',msg)

    def test_citations(self):
        evidence='Application charge S$105 [S1]'
        self.assertTrue(worker.validate_summary('Application costs S$105. [S1]',evidence))
        for bad in ['S$105 [S2]', 'S$900 [S1]', 'S$105']:
            self.assertFalse(worker.validate_summary(bad,evidence))
