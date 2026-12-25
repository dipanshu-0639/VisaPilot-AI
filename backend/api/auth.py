"""JSON credentials and HTTP Bearer authentication for the local API."""
from collections import deque
from contextlib import contextmanager
from threading import Lock
from time import monotonic
from uuid import UUID, uuid4

import jwt
from fastapi import APIRouter, Depends, HTTPException
from fastapi.exceptions import RequestValidationError
from fastapi.routing import APIRoute
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from pydantic import BaseModel, ConfigDict, EmailStr, Field, SecretStr, field_validator
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from sqlalchemy.orm import Session

from ..auth import security
from ..auth.configure import signing_key
from ..database.connection import get_engine
from ..database.models import User


class PrivateRoute(APIRoute):
    def get_route_handler(self):
        original = super().get_route_handler()

        async def safe(request):
            try:
                return await original(request)
            except RequestValidationError:
                # Default validation responses may include the submitted password.
                raise HTTPException(422, "Use a valid email and a 15-128 character password.") from None

        return safe


router = APIRouter(prefix="/api/v1/auth", tags=["Authentication"], route_class=PrivateRoute)
bearer = HTTPBearer(auto_error=False)
_recent = deque()
_lock = Lock()


def limit():
    # Shared budget for this single-process, localhost-only setup.
    with _lock:
        now = monotonic()
        while _recent and now - _recent[0] >= 60:
            _recent.popleft()
        if len(_recent) >= 30:
            raise HTTPException(429, "Try again in one minute.", headers={"Retry-After":"60"})
        _recent.append(now)


class Credentials(BaseModel):
    model_config = ConfigDict(extra="forbid")
    email: EmailStr = Field(max_length=254)
    password: SecretStr = Field(min_length=15, max_length=128)

    @field_validator("password")
    @classmethod
    def nonblank(cls, value):
        if not value.get_secret_value().strip():
            raise ValueError("Blank password")
        return value


class Account(BaseModel):
    id: UUID
    email: str


class Token(BaseModel):
    access_token: str
    token_type: str = "bearer"
    expires_in: int = security.TTL


def key():
    try:
        return signing_key()
    except (OSError, ValueError):
        raise HTTPException(503, "Authentication configuration unavailable") from None


@contextmanager
def database():
    try:
        with Session(get_engine(), expire_on_commit=False) as session:
            yield session
    except (SQLAlchemyError, OSError, ValueError):
        raise HTTPException(503, "Authentication database unavailable") from None


@router.post("/register", status_code=201, dependencies=[Depends(limit), Depends(key)])
def register(data: Credentials) -> Account:
    user = User(id=uuid4(), email=data.email.lower(),
                password_hash=security.hash_password(data.password.get_secret_value()))
    with database() as session:
        session.add(user)
        try:
            session.commit()
        except IntegrityError as error:
            session.rollback()
            if getattr(error.orig, "sqlstate", None) == "23505" or getattr(
                    error.orig, "sqlite_errorname", "") == "SQLITE_CONSTRAINT_UNIQUE":
                raise HTTPException(409, "Email already registered") from None
            raise
        return Account(id=user.id, email=user.email)


@router.post("/login", dependencies=[Depends(limit)])
def login(data: Credentials, secret: bytes = Depends(key)) -> Token:
    with database() as session:
        user = session.scalar(select(User).where(User.email == data.email.lower()))
    valid = security.matches(user.password_hash if user else None, data.password.get_secret_value())
    if not (valid and user and user.is_active):
        raise HTTPException(401, "Invalid email or password")
    return Token(access_token=security.issue(user.id, secret))


def current_user(credentials: HTTPAuthorizationCredentials | None = Depends(bearer),
                 secret: bytes = Depends(key)) -> Account:
    denied = HTTPException(401, "Sign in again", headers={"WWW-Authenticate":"Bearer"})
    if not credentials:
        raise denied
    try:
        user_id = security.subject(credentials.credentials, secret)
    except (jwt.InvalidTokenError, ValueError, TypeError):
        raise denied from None
    with database() as session:
        user = session.get(User, user_id)
        if not user or not user.is_active:
            raise denied
        return Account(id=user.id, email=user.email)


@router.get("/me")
def me(account: Account = Depends(current_user)) -> Account:
    return account
