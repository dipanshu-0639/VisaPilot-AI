"""Only migrate the configured local VisaPilot database."""
from alembic import context
from alembic.util import CommandError
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from backend.database.connection import DB, USER, get_engine
from backend.database.models import Base

if context.is_offline_mode():
    raise CommandError("Use an online connection to verify the database and role.")

try:
    engine = get_engine()
    with engine.begin() as connection:
        actual = connection.execute(text(
            "SELECT current_database(), current_user, current_schema()")).one()
        if tuple(actual) != (DB, USER, "public"):
            raise CommandError("Expected visapilot_db, visapilot_user, public.")
        connection.exec_driver_sql("SET LOCAL lock_timeout = '4s'")
        context.configure(connection=connection, target_metadata=Base.metadata,
                          compare_type=True, compare_server_default=True)
        with context.begin_transaction():
            context.run_migrations()
except (SQLAlchemyError, ValueError, OSError) as exc:
    raise CommandError(f"Database operation failed ({type(exc).__name__}). Check Phase 10A login and existing schema.") from None
