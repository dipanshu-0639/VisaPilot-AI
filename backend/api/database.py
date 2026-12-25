from fastapi import APIRouter, HTTPException
from sqlalchemy.exc import SQLAlchemyError
from ..database.connection import get_engine, verify

router = APIRouter()


@router.get("/api/v1/database/health", tags=["Database"],
            responses={503: {"description": "Database unavailable"}})
def database_health():
    try:
        if verify(get_engine()):
            return {"status": "ok", "database": "connected"}
    except (SQLAlchemyError, OSError, ValueError):
        pass
    raise HTTPException(503, "Database unavailable")
