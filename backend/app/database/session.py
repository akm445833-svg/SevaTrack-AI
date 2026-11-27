"""SQLAlchemy engine, session factory and database session dependency."""
from __future__ import annotations

import logging
from collections.abc import Generator

from sqlalchemy import create_engine, event
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import NullPool

from app.core.config import settings
from app.models.base import Base

logger = logging.getLogger(__name__)


def _normalise_database_url(url: str) -> str:
    if url.startswith("postgres://"):
        return url.replace("postgres://", "postgresql+psycopg2://", 1)
    if url.startswith("postgresql://"):
        return url.replace("postgresql://", "postgresql+psycopg2://", 1)
    return url


DATABASE_URL = _normalise_database_url(settings.database_url)
IS_SQLITE = DATABASE_URL.startswith("sqlite")

engine_kwargs: dict = {"echo": settings.sql_echo, "future": True}
if IS_SQLITE:
    engine_kwargs["connect_args"] = {"check_same_thread": False}
else:
    engine_kwargs.update(
        pool_pre_ping=True,
        connect_args={"connect_timeout": settings.db_connect_timeout_seconds},
    )
    if settings.db_pool_mode.strip().lower() == "null":
        # Serverless: one short-lived connection per request avoids exhausting
        # PostgreSQL's connection limit across many function instances.
        engine_kwargs["poolclass"] = NullPool
    else:
        engine_kwargs.update(
            pool_size=settings.db_pool_size,
            max_overflow=settings.db_pool_max_overflow,
            pool_recycle=settings.db_pool_recycle_seconds,
        )

engine: Engine = create_engine(DATABASE_URL, **engine_kwargs)

if IS_SQLITE:

    @event.listens_for(engine, "connect")
    def _enable_sqlite_foreign_keys(dbapi_connection, connection_record):  # noqa: ANN001
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()


SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False, expire_on_commit=False)


def get_db() -> Generator[Session, None, None]:
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def init_db() -> None:
    """Create tables if they do not exist (development convenience only).

    Deployed environments apply schema changes exclusively through Alembic. This
    guard prevents an application startup (including test clients pointed at a
    real environment) from silently creating tables outside development.
    """
    if settings.environment.strip().lower() != "development":
        logger.info(
            "Schema changes are managed by Alembic (environment=%s); create_all skipped",
            settings.environment,
        )
        return

    # Import models so metadata is populated.
    import app.models  # noqa: F401

    Base.metadata.create_all(bind=engine)
    logger.info("Database tables ready (%s)", "sqlite" if IS_SQLITE else "postgresql")
