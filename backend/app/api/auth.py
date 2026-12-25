"""Sign-in, rotating refresh tokens and sign-out."""
from __future__ import annotations

import uuid
from datetime import timedelta

from fastapi import APIRouter, Request
from pydantic import EmailStr, SecretStr
from sqlalchemy import select, update
from sqlalchemy.orm import Session

from .. import models as m
from ..core import audit
from ..core.config import get_settings
from ..core.db import session_scope
from ..core.errors import AppError, invalid
from ..core.ratelimit import limiter
from ..core.security import create_access_token, hash_password, hash_token, new_refresh_token, now, password_problem, verify_password
from .deps import Db, User, client_ip, log
from .schemas import Body, iso

router = APIRouter(prefix="/auth", tags=["auth"])


class Login(Body):
    email: EmailStr
    password: SecretStr
    device: str | None = None


class Refresh(Body):
    refresh_token: SecretStr


class NewPassword(Body):
    current_password: SecretStr
    new_password: SecretStr


def profile(s: Session, user: m.User) -> dict:
    permissions = sorted(s.scalars(select(m.RolePermission.permission_id).where(m.RolePermission.role_id == user.role_id)))
    role = s.get(m.Role, user.role_id)
    return {"id": str(user.id), "email": user.email, "name": user.full_name, "role": user.role_id, "role_name": role.name if role else user.role_id,
            "staff_id": str(user.staff_id) if user.staff_id else None, "permissions": permissions, "must_change_password": user.must_change_password}


def _issue(s: Session, user: m.User, session_id: uuid.UUID, device: str | None) -> dict:
    raw, hashed = new_refresh_token()
    s.add(m.RefreshToken(user_id=user.id, session_id=session_id, token_hash=hashed, device=(device or "")[:160] or None, expires_at=now() + timedelta(days=get_settings().refresh_token_days)))
    access, seconds = create_access_token(user.id, session_id)
    return {"access_token": access, "expires_in": seconds, "refresh_token": raw, "user": profile(s, user)}


@router.post("/login")
def login(body: Login, request: Request) -> dict:
    """Returns a short-lived access token and a refresh token. Repeated failures lock the account for a while."""
    settings, ip = get_settings(), client_ip(request)
    limiter.check("login", ip, settings.rate_login)
    email = body.email.lower()
    problem: AppError | None = None
    with session_scope() as s:
        user = s.scalar(select(m.User).where(m.User.email == email).with_for_update())
        locked = bool(user and user.locked_until and user.locked_until > now())
        correct = verify_password(user.password_hash if user else None, body.password.get_secret_value())
        if user and locked:
            problem = AppError(423, "account_locked", f"Too many failed attempts. Try again after {settings.lockout_minutes} minutes.")
            audit.record(s, "auth.login_blocked", actor=email, entity_type="user", entity_id=user.id, ip=ip)
        elif not user or not correct or not user.is_active:
            problem = AppError(401, "wrong_credentials", "The email or password is not correct.")
            if user:
                user.failed_logins += 1
                if user.failed_logins >= settings.max_failed_logins:
                    user.locked_until, user.failed_logins = now() + timedelta(minutes=settings.lockout_minutes), 0
            audit.record(s, "auth.login_failed", actor=email if user else "unknown account", entity_type="user" if user else None, entity_id=user.id if user else None, ip=ip)
        else:
            user.failed_logins, user.locked_until, user.last_login_at = 0, None, now()
            result = _issue(s, user, uuid.uuid4(), body.device)
            audit.record(s, "auth.login", actor=user.email, actor_id=user.id, entity_type="user", entity_id=user.id, ip=ip)
    if problem:  # raised after the transaction, so the failed attempt is saved
        raise problem
    return result


@router.post("/refresh")
def refresh(body: Refresh, request: Request) -> dict:
    """Swaps a refresh token for a new pair. Each token works once; using an old one again ends the whole session."""
    limiter.check("refresh", client_ip(request), get_settings().rate_login * 6)
    ended = AppError(401, "session_ended", "Your session has ended. Please sign in again.")
    stolen = False
    with session_scope() as s:
        token = s.scalar(select(m.RefreshToken).where(m.RefreshToken.token_hash == hash_token(body.refresh_token.get_secret_value())).with_for_update())
        user = s.get(m.User, token.user_id) if token else None
        if not token or token.revoked_at or token.expires_at <= now() or not user or not user.is_active:
            raise ended
        if token.used_at:
            # A phone that lost its connection may repeat the last request within a few seconds; anything later is suspicious.
            stolen = now() - token.used_at > timedelta(seconds=30)
            if stolen:
                s.execute(update(m.RefreshToken).where(m.RefreshToken.session_id == token.session_id, m.RefreshToken.revoked_at.is_(None)).values(revoked_at=now()))
                audit.record(s, "auth.refresh_reused", actor=user.email, actor_id=user.id, entity_type="user", entity_id=user.id, ip=client_ip(request))
        if not stolen:
            token.used_at = token.used_at or now()
            result = _issue(s, user, token.session_id, token.device)
    if stolen:
        raise ended
    return result


@router.post("/logout", status_code=204)
def logout(user: User, s: Db) -> None:
    """Ends this session on the server."""
    s.execute(update(m.RefreshToken).where(m.RefreshToken.session_id == user.session_id, m.RefreshToken.revoked_at.is_(None)).values(revoked_at=now()))
    log(s, user, "auth.logout", "user", user.id)


@router.get("/me")
def me(user: User, s: Db) -> dict:
    """The signed-in person and what they may do."""
    return profile(s, s.get(m.User, user.id))


@router.post("/password", status_code=204)
def change_password(body: NewPassword, user: User, s: Db) -> None:
    """Sets a new password and ends all other sessions."""
    account = s.get(m.User, user.id)
    limiter.check("password", str(user.id), 5)
    if not verify_password(account.password_hash, body.current_password.get_secret_value()):
        raise invalid("wrong_password", "The current password is not correct.")
    fresh = body.new_password.get_secret_value()
    if problem := password_problem(fresh):
        raise invalid("weak_password", problem)
    if fresh == body.current_password.get_secret_value():
        raise invalid("same_password", "Choose a password you have not used here before.")
    account.password_hash, account.must_change_password = hash_password(fresh), False
    s.execute(update(m.RefreshToken).where(m.RefreshToken.user_id == user.id, m.RefreshToken.session_id != user.session_id, m.RefreshToken.revoked_at.is_(None)).values(revoked_at=now()))
    log(s, user, "auth.password_changed", "user", user.id)


@router.get("/sessions")
def sessions(user: User, s: Db) -> list[dict]:
    """Devices that are signed in."""
    rows = s.scalars(select(m.RefreshToken).where(m.RefreshToken.user_id == user.id, m.RefreshToken.revoked_at.is_(None), m.RefreshToken.used_at.is_(None), m.RefreshToken.expires_at > now()).order_by(m.RefreshToken.created_at.desc()))
    return [{"session_id": str(r.session_id), "device": r.device, "last_used_at": iso(r.created_at), "current": r.session_id == user.session_id} for r in rows]


@router.delete("/sessions/{session_id}", status_code=204)
def end_session(session_id: uuid.UUID, user: User, s: Db) -> None:
    """Signs one device out."""
    s.execute(update(m.RefreshToken).where(m.RefreshToken.user_id == user.id, m.RefreshToken.session_id == session_id, m.RefreshToken.revoked_at.is_(None)).values(revoked_at=now()))
    log(s, user, "auth.session_ended", "user", user.id)
