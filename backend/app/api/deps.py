"""Who is calling, what they may do, and a database session limited to what they may see."""
from __future__ import annotations

import uuid
from collections.abc import Iterator
from dataclasses import dataclass
from typing import Annotated

from fastapi import Depends, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import exists, select
from sqlalchemy.orm import Session

from .. import models as m
from ..core import audit
from ..core.config import get_settings
from ..core.db import Scope, session_scope
from ..core.errors import AppError, forbidden
from ..core.permissions import scope_kind
from ..core.ratelimit import limiter
from ..core.security import now, read_access_token
from ..services.pipeline import erase_files

_bearer = HTTPBearer(auto_error=False)


@dataclass(frozen=True)
class Principal:
    id: uuid.UUID
    email: str
    name: str
    role: str
    staff_id: uuid.UUID | None
    permissions: frozenset[str]
    session_id: uuid.UUID
    ip: str
    must_change_password: bool = False

    def can(self, permission: str) -> bool:
        return permission in self.permissions

    def need(self, permission: str) -> None:
        if permission not in self.permissions:
            raise forbidden()

    @property
    def scope(self) -> Scope:
        return Scope(scope_kind(set(self.permissions)), self.id, self.staff_id)


def client_ip(request: Request) -> str:
    return request.client.host if request.client else "unknown"


def current(request: Request, token: Annotated[HTTPAuthorizationCredentials | None, Depends(_bearer)]) -> Principal:
    ip = client_ip(request)
    claims = read_access_token(token.credentials) if token else None
    if claims is None:
        limiter.check("anonymous", ip, get_settings().rate_default)
        raise AppError(401, "not_signed_in", "Please sign in again.")
    limiter.check("user", str(claims.user_id), get_settings().rate_default)
    with session_scope() as s:
        user = s.get(m.User, claims.user_id)
        live = s.scalar(select(exists().where(m.RefreshToken.session_id == claims.session_id, m.RefreshToken.user_id == claims.user_id, m.RefreshToken.revoked_at.is_(None), m.RefreshToken.expires_at > now())))
        if user is None or not user.is_active or not live:  # signing out or disabling an account takes effect at once
            raise AppError(401, "session_ended", "Your session has ended. Please sign in again.")
        allowed = frozenset(s.scalars(select(m.RolePermission.permission_id).where(m.RolePermission.role_id == user.role_id)))
        request.state.user_id = str(user.id)  # for the access log
        principal = Principal(user.id, user.email, user.full_name, user.role_id, user.staff_id, allowed, claims.session_id, ip, user.must_change_password)
    if principal.must_change_password and not request.url.path.endswith(("/auth/me", "/auth/password", "/auth/logout")):
        raise AppError(403, "password_change_required", "Set a new password before continuing.")
    return principal


User = Annotated[Principal, Depends(current)]


def database(user: User) -> Iterator[Session]:
    """Commits when the request succeeds. PostgreSQL also applies the caller's scope to every query."""
    with session_scope(user.scope) as s:
        s.info["principal"] = user
        yield s
    erase_files(s)  # only after the transaction succeeded


Db = Annotated[Session, Depends(database, scope="function")]


def requires(*permissions: str):
    """Route dependency: every listed permission is needed."""
    def check(user: User) -> Principal:
        for p in permissions:
            user.need(p)
        return user

    check.permissions = permissions  # read by app.reference for the API document
    return Depends(check)


def log(s: Session, user: Principal, action: str, entity_type: str | None = None, entity_id=None, **detail) -> None:
    audit.record(s, action, actor=user.email, actor_id=user.id, ip=user.ip, entity_type=entity_type, entity_id=entity_id, **detail)
