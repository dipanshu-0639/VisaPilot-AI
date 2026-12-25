import unittest
from unittest.mock import Mock
from typing import get_args
from backend.api.readiness_help import Topic,guide

class GuideTests(unittest.TestCase):
    def test_public_guide_coverage(self):
        worker=Mock()
        for country in ("Singapore","Japan","UAE","Thailand"):
            for topic in get_args(Topic):
                self.assertTrue(guide(country,topic,False,worker)["sources"])
        worker.assert_not_called()

    def test_payload(self):
        worker=Mock(return_value={"summary":"Review the booking [S1]\nCheck the guide [S2]"})
        result=guide("Japan","dates",True,worker)
        self.assertEqual(result["provider"],"gemini")
        self.assertEqual(set(worker.call_args.args[0]),{"guide","destination","category","focus","evidence"})
        with self.assertRaises(ValueError):
            guide("Japan","a free text question",True,worker)
        worker.assert_called_once()

    def test_unavailable(self):
        result=guide("Singapore","photo",True,lambda request:{"reason":"test offline"})
        self.assertEqual(result["provider"],"local")
        self.assertEqual(result["fallback"],"test offline")
