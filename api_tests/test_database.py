import unittest
from tempfile import TemporaryDirectory
from pathlib import Path
from unittest.mock import patch
from dotenv import dotenv_values
from sqlalchemy.exc import OperationalError
from backend.database import configure as cfg
from test_api import client

URL = "/api/v1/database/health"


class DatabaseTests(unittest.TestCase):
    @patch("backend.api.database.get_engine")
    def test_health(self, engine):
        conn = engine.return_value.connect.return_value.__enter__.return_value
        conn.execute.return_value.one.return_value = ('visapilot_db', 'visapilot_user', 1)
        self.assertEqual(client.get(URL).json(), {"status":"ok","database":"connected"})
        conn.execute.return_value.one.return_value = ('postgres','postgres',1)
        self.assertEqual(client.get(URL).status_code, 503)

    @patch("backend.api.database.get_engine")
    def test_unavailable(self, engine):
        for err in [ValueError("secret"), OperationalError(None,None,Exception("secret"))]:
            engine.side_effect = err
            response = client.get(URL)
            self.assertEqual(response.status_code, 503)
            self.assertNotIn("secret", response.text)
            self.assertEqual(client.get("/api/v1/health").status_code, 200)

    @patch("backend.database.configure.verify")
    def test_config(self, check):
        with TemporaryDirectory() as d, patch.object(cfg, "ENV", Path(d)/".env"):
            cfg.ENV.write_bytes(b"GEMINI_API_KEY=example")
            password = r"a'b#@:\x${test}"
            check.return_value = False
            with self.assertRaises(SystemExit):
                cfg.configure(password)
            self.assertEqual(cfg.ENV.read_bytes(), b"GEMINI_API_KEY=example")
            check.return_value = True
            cfg.configure(password)
            cfg.configure(password)
            self.assertEqual(cfg.ENV.read_text().count(cfg.KEY), 1)
            self.assertEqual(dotenv_values(cfg.ENV, interpolate=False),
                             {"GEMINI_API_KEY":"example",cfg.KEY:password})
