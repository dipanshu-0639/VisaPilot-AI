import unittest
from pathlib import Path

from alembic.config import Config
from alembic.script import ScriptDirectory
from sqlalchemy.dialects import postgresql
from sqlalchemy.schema import CreateTable
from backend.database.models import Base


class SchemaTests(unittest.TestCase):
    def test_tables(self):
        self.assertEqual(set(Base.metadata.tables), {
            "users", "user_profiles", "visa_applications", "documents",
            "readiness_reports", "generated_forms", "chat_sessions", "trip_plans", "trip_expenses", "chat_messages"})
        for table in Base.metadata.sorted_tables:
            ddl = str(CreateTable(table).compile(dialect=postgresql.dialect()))
            self.assertIn("UUID", ddl)
            self.assertIn("TIMESTAMP WITH TIME ZONE", ddl)
            if table.name != "users":
                self.assertEqual(len(table.foreign_keys), 1)

    def test_metadata_only(self):
        for name in ("documents", "generated_forms"):
            fields = set(Base.metadata.tables[name].columns.keys())
            self.assertLessEqual(fields, {"id","created_at","application_id",
                                          "form_type","document_type","requires_review","trip_destination","trip_arrival","trip_departure","source_mode","operation_id"})

    def test_revision(self):
        cfg = Config(str(Path(__file__).resolve().parents[1] / "alembic.ini"))
        scripts = ScriptDirectory.from_config(cfg)
        self.assertEqual(scripts.get_bases(), ["10b001"])
        self.assertEqual(len(scripts.get_heads()), 1)
