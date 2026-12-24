"""Alembic environment for the WEAVE metadata database."""

from __future__ import annotations

import contextlib
import os
from logging.config import fileConfig
from pathlib import Path

from alembic import context
from sqlalchemy import engine_from_config, pool
from weave_api.db.models import Base
from weave_api.db.session import normalize_database_url

config = context.config

if config.config_file_name is not None:
    with contextlib.suppress(Exception):
        fileConfig(config.config_file_name, disable_existing_loggers=False)

target_metadata = Base.metadata


def _database_url() -> str:
    configured = config.get_main_option("sqlalchemy.url") or ""
    env_url = os.environ.get("WEAVE_DATABASE_URL") or os.environ.get("DATABASE_URL")
    if env_url and (
        not configured or configured == "sqlite:///./artifacts/weave.db"
    ):
        configured = env_url
    if not configured:
        configured = "sqlite:///./artifacts/weave.db"
    return normalize_database_url(configured)


def run_migrations_offline() -> None:
    url = _database_url()
    context.configure(
        url=url,
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
        compare_type=True,
    )
    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    url = _database_url()
    if url.startswith("sqlite:///") and ":memory:" not in url:
        raw_path = url[len("sqlite:///") :]
        if raw_path and raw_path != ":memory:":
            Path(raw_path).parent.mkdir(parents=True, exist_ok=True)
    configuration = config.get_section(config.config_ini_section, {}) or {}
    configuration["sqlalchemy.url"] = url
    connectable = engine_from_config(
        configuration,
        prefix="sqlalchemy.",
        poolclass=pool.NullPool,
        future=True,
    )
    with connectable.connect() as connection:
        context.configure(
            connection=connection,
            target_metadata=target_metadata,
            compare_type=True,
        )
        with context.begin_transaction():
            context.run_migrations()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
