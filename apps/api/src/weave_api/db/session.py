"""SQLAlchemy engine/session factory with SQLite fallback and Postgres support."""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
from typing import Any

from fastapi import Request
from sqlalchemy import create_engine, event, text
from sqlalchemy.engine import Engine, make_url
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from weave_api.config import Settings
from weave_api.db.models import Base


def normalize_database_url(database_url: str) -> str:
    """Use the psycopg v3 driver when a plain PostgreSQL URL is supplied."""
    if database_url.startswith("postgres://"):
        return "postgresql+psycopg://" + database_url[len("postgres://") :]
    if database_url.startswith("postgresql://"):
        return "postgresql+psycopg://" + database_url[len("postgresql://") :]
    return database_url


def _prepare_sqlite_path(url_database: str | None) -> None:
    if not url_database or url_database == ":memory:":
        return
    path = Path(url_database)
    if path.parent and str(path.parent) not in {"", "."}:
        path.parent.mkdir(parents=True, exist_ok=True)


def create_engine_for_settings(settings: Settings) -> Engine:
    database_url = normalize_database_url(settings.database_url)
    url = make_url(database_url)
    kwargs: dict[str, Any] = {"pool_pre_ping": True, "future": True}
    is_sqlite = url.get_backend_name() == "sqlite"
    if is_sqlite:
        _prepare_sqlite_path(url.database)
        memory = not url.database or url.database == ":memory:"
        kwargs["connect_args"] = {"check_same_thread": False, "timeout": 30}
        if memory:
            kwargs["poolclass"] = StaticPool
        engine = create_engine(database_url, **kwargs)

        @event.listens_for(engine, "connect")
        def _set_sqlite_pragmas(dbapi_connection: Any, _record: Any) -> None:
            cursor = dbapi_connection.cursor()
            try:
                cursor.execute("PRAGMA foreign_keys=ON")
                cursor.execute("PRAGMA busy_timeout=30000")
            finally:
                cursor.close()

        return engine
    return create_engine(database_url, **kwargs)


class Database:
    """Small wrapper around an Engine and session factory."""

    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self.engine: Engine = create_engine_for_settings(settings)
        self.session_factory: sessionmaker[Session] = sessionmaker(
            bind=self.engine,
            expire_on_commit=False,
            autoflush=True,
        )

    @property
    def is_sqlite(self) -> bool:
        return self.engine.dialect.name == "sqlite"

    def create_all(self) -> None:
        Base.metadata.create_all(self.engine)

    def drop_all(self) -> None:
        Base.metadata.drop_all(self.engine)

    @contextmanager
    def session(self) -> Iterator[Session]:
        session = self.session_factory()
        try:
            yield session
            session.commit()
        except Exception:
            session.rollback()
            raise
        finally:
            session.close()

    @contextmanager
    def read_session(self) -> Iterator[Session]:
        session = self.session_factory()
        try:
            yield session
        finally:
            session.close()

    def health_check(self) -> bool:
        try:
            with self.engine.connect() as connection:
                connection.execute(text("SELECT 1"))
            return True
        except Exception:
            return False

    def dispose(self) -> None:
        self.engine.dispose()


def create_database(settings: Settings, *, create_schema: bool | None = None) -> Database:
    database = Database(settings)
    should_create = settings.auto_create_schema if create_schema is None else create_schema
    if should_create:
        database.create_all()
    return database


def get_db_session(request: Request) -> Iterator[Session]:
    """FastAPI dependency yielding a request-scoped session (no auto-commit)."""
    factory: sessionmaker[Session] = request.app.state.db.session_factory
    session = factory()
    try:
        yield session
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()


__all__ = [
    "Database",
    "create_database",
    "create_engine_for_settings",
    "get_db_session",
    "normalize_database_url",
]
