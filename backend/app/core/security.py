"""Password hashing, access tokens and rotating refresh tokens."""
from __future__ import annotations

import hashlib
import secrets
import uuid
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone

import jwt
from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError, VerifyMismatchError

from .config import get_settings

_hasher = PasswordHasher(time_cost=3, memory_cost=48 * 1024, parallelism=2)
_DUMMY = _hasher.hash("timing-equaliser")
ALGORITHM = "HS256"
ISSUER = "astrolaabh-intelligence"


def now() -> datetime:
    return datetime.now(timezone.utc)


def hash_password(password: str) -> str:
    return _hasher.hash(password)


def verify_password(stored: str | None, password: str) -> bool:
    """Always performs one hash so a missing account takes as long as a wrong password."""
    try:
        return _hasher.verify(stored or _DUMMY, password) and stored is not None
    except (VerifyMismatchError, VerificationError, InvalidHashError):
        return False


def password_problem(password: str) -> str | None:
    if len(password) < 10:
        return "Use at least 10 characters."
    if password.isdigit() or password.isalpha():
        return "Mix letters with numbers or symbols."
    if len(set(password)) < 5:
        return "Use more varied characters."
    return None


@dataclass(frozen=True)
class AccessClaims:
    user_id: uuid.UUID
    session_id: uuid.UUID


def create_access_token(user_id: uuid.UUID, session_id: uuid.UUID) -> tuple[str, int]:
    settings = get_settings()
    seconds = settings.access_token_minutes * 60
    issued = now()
    payload = {
        "sub": str(user_id), "sid": str(session_id), "jti": secrets.token_hex(8), "iss": ISSUER, "typ": "access",
        "iat": issued, "exp": issued + timedelta(seconds=seconds),
    }
    return jwt.encode(payload, settings.jwt_secret.get_secret_value(), algorithm=ALGORITHM), seconds


def read_access_token(token: str) -> AccessClaims | None:
    try:
        payload = jwt.decode(
            token, get_settings().jwt_secret.get_secret_value(), algorithms=[ALGORITHM], issuer=ISSUER,
            options={"require": ["exp", "sub", "sid", "typ"]},
        )
        if payload["typ"] != "access":
            return None
        return AccessClaims(uuid.UUID(payload["sub"]), uuid.UUID(payload["sid"]))
    except (jwt.PyJWTError, ValueError, KeyError):
        return None


def new_refresh_token() -> tuple[str, str]:
    """Returns (token for the client, hash for the database). The raw token is never stored."""
    token = secrets.token_urlsafe(48)
    return token, hash_token(token)


def hash_token(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()
