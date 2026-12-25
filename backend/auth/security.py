from datetime import datetime, timezone, timedelta
from secrets import token_urlsafe
from threading import BoundedSemaphore
from uuid import UUID, uuid4

import jwt
from argon2 import PasswordHasher, Type
from argon2.exceptions import InvalidHashError, VerificationError

TTL = 900
ISSUER = "visapilot"
AUDIENCE = "visapilot-api"
_hasher = PasswordHasher(time_cost=3, memory_cost=65536, parallelism=2, type=Type.ID)
_dummy = _hasher.hash(token_urlsafe(32))
_slots = BoundedSemaphore(2)


def hash_password(password):
    with _slots:
        return _hasher.hash(password)


def matches(encoded, password):
    with _slots:
        try:
            valid = _hasher.verify(encoded or _dummy, password)
            return bool(encoded) and valid
        except (InvalidHashError, VerificationError):
            return False


def issue(user_id, key):
    now = datetime.now(timezone.utc)
    return jwt.encode(dict(sub=str(user_id), iss=ISSUER, aud=AUDIENCE,
                           iat=now, exp=now + timedelta(seconds=TTL),
                           jti=str(uuid4()), purpose="access"), key, algorithm="HS256")


def subject(token, key):
    claims = jwt.decode(token, key, algorithms=["HS256"], issuer=ISSUER,
                        audience=AUDIENCE, options={"require": [
                            "sub","iat","exp","iss","aud","jti","purpose"]})
    if claims["purpose"] != "access":
        raise ValueError("Unexpected purpose")
    return UUID(claims["sub"])
