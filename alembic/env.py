"""Alembic migration environment supporting PostgreSQL (DATABASE_URL) and SQLite."""
from __future__ import annotations

from logging.config import fileConfig

from sqlalchemy import pool

from alembic import context
from backend.app.core.db import get_database_url
from backend.app.core.env import load_project_env
from backend.app.core.schema import metadata

load_project_env()

config = context.config
if config.config_file_name is not None:
    fileConfig(config.config_file_name, disable_existing_loggers=False)

target_metadata = metadata


def _resolve_url() -> str:
    override = config.get_main_option("sqlalchemy.url")
    if override:
        return override
    return get_database_url()


def run_migrations_offline() -> None:
    url = _resolve_url()
    context.configure(
        url=url,
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
    )
    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    from sqlalchemy import create_engine

    url = _resolve_url()
    connectable = create_engine(url, poolclass=pool.NullPool, future=True)

    with connectable.connect() as connection:
        context.configure(connection=connection, target_metadata=target_metadata)
        with context.begin_transaction():
            context.run_migrations()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
