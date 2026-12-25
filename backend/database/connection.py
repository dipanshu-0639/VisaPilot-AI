from functools import lru_cache
from pathlib import Path

from dotenv import dotenv_values
from sqlalchemy import URL, create_engine, text

ENV = Path(__file__).resolve().parents[2] / ".env"
KEY = "VISAPILOT_DB_PASSWORD"
USER = "visapilot_user"
DB = "visapilot_db"


def build_engine(password):
    if not password:
        raise ValueError("Database password missing")
    url = URL.create("postgresql+psycopg", username=USER, password=password,
                     host="127.0.0.1", port=5432, database=DB)
    return create_engine(url, pool_pre_ping=True, pool_size=3, max_overflow=2,
                         pool_timeout=4, hide_parameters=True,
                         connect_args={"connect_timeout": 4, "options": "-c statement_timeout=5000"})


@lru_cache(maxsize=1)
def get_engine():
    return build_engine(dotenv_values(ENV, interpolate=False, encoding="utf-8-sig").get(KEY))


def verify(engine):
    with engine.connect() as conn:
        row = conn.execute(text("SELECT current_database(), current_user, 1")).one()
        return tuple(row) == (DB, USER, 1)
