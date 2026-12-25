"""Run locally with python -m backend.database.configure."""
from getpass import getpass
import sys

from dotenv import dotenv_values
from sqlalchemy.exc import SQLAlchemyError
from .connection import ENV, KEY, build_engine, verify


def configure(password):
    if ENV.is_symlink():
        raise SystemExit("Linked .env skipped.")
    if not password or any(c in password for c in "\r\n\0"):
        raise SystemExit("Enter a nonempty single-line password.")
    engine = build_engine(password)
    try:
        if not verify(engine):
            raise SystemExit("Unexpected database or role. No changes made.")
    except (OSError, SQLAlchemyError):
        raise SystemExit("Login failed. Check PostgreSQL, port 5432 and visapilot_user password. No changes made.") from None
    finally:
        engine.dispose()
    values = dotenv_values(ENV, interpolate=False, encoding="utf-8-sig")
    if KEY in values:
        if values[KEY] == password:
            return
        raise SystemExit("A different VISAPILOT_DB_PASSWORD already exists. Remove only that line and retry.")
    escaped = password.replace("\\", "\\\\").replace("'", "\\'")
    with ENV.open("a", encoding="utf-8") as stream:
        stream.write(f"\n{KEY}='{escaped}'\n")


if __name__ == "__main__":
    if not sys.stdin.isatty():
        sys.exit("Run in an interactive terminal.")
    configure(getpass("visapilot_user password (hidden): "))
    print("Connected to visapilot_db as visapilot_user. Local .env configured.")
