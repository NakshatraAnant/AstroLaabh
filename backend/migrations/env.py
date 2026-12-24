from __future__ import annotations

import os

from alembic import context
from sqlalchemy import create_engine

from app import models  # noqa: F401  (registers the tables)
from app.core.config import get_settings
from app.core.db import Base

target_metadata = Base.metadata


def owner_url() -> str:
    url = os.environ.get("ASTRO_MIGRATION_URL") or get_settings().database_owner_url
    if not url:
        raise SystemExit("Set ASTRO_DATABASE_OWNER_URL to run migrations; the application role cannot change the schema.")
    return url


def run_offline() -> None:
    context.configure(url=owner_url(), target_metadata=target_metadata, literal_binds=True)
    with context.begin_transaction():
        context.run_migrations()


def run_online() -> None:
    with create_engine(owner_url()).connect() as connection:
        context.configure(connection=connection, target_metadata=target_metadata, compare_type=True)
        with context.begin_transaction():
            context.run_migrations()


run_offline() if context.is_offline_mode() else run_online()
