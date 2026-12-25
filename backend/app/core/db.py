"""Database engine and sessions.

Every session carries an access scope. PostgreSQL row-level security policies read it, so a query that
forgets a filter still cannot return another employee's conversations. No scope means no rows.
"""
from __future__ import annotations

import uuid
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from functools import lru_cache

from sqlalchemy import Engine, MetaData, create_engine, event, text
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from .config import get_settings

NAMING = {
    "ix": "ix_%(table_name)s_%(column_0_N_name)s",
    "uq": "uq_%(table_name)s_%(column_0_N_name)s",
    "ck": "ck_%(table_name)s_%(constraint_name)s",
    "fk": "fk_%(table_name)s_%(column_0_name)s_%(referred_table_name)s",
    "pk": "pk_%(table_name)s",
}


class Base(DeclarativeBase):
    metadata = MetaData(naming_convention=NAMING)


@dataclass(frozen=True)
class Scope:
    """Who is asking. kind 'all' sees every conversation, 'own' only their own, 'none' nothing."""

    kind: str = "none"
    user_id: uuid.UUID | None = None
    staff_id: uuid.UUID | None = None


SYSTEM = Scope("all")


@lru_cache
def engine() -> Engine:
    return create_engine(get_settings().database_url, pool_size=8, max_overflow=8, pool_pre_ping=True, pool_recycle=1800)


@lru_cache
def _factory() -> sessionmaker[Session]:
    factory = sessionmaker(engine(), expire_on_commit=False)

    @event.listens_for(factory, "after_begin")
    def _apply_scope(session: Session, _transaction, connection) -> None:
        scope: Scope = session.info.get("scope") or Scope()
        connection.execute(
            text("select set_config('app.scope', :k, true), set_config('app.user_id', :u, true), set_config('app.staff_id', :s, true)"),
            {"k": scope.kind, "u": str(scope.user_id or ""), "s": str(scope.staff_id or "")},
        )

    return factory


@contextmanager
def session_scope(scope: Scope = SYSTEM) -> Iterator[Session]:
    """Transactional session: commits on success, rolls back on any error."""
    session = _factory()(info={"scope": scope})
    try:
        yield session
        session.commit()
    except BaseException:
        session.rollback()
        raise
    finally:
        session.close()
