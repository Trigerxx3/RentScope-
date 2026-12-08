"""Database engine, session factory, and schema bootstrap utilities."""

from collections.abc import Generator
from pathlib import Path

from sqlalchemy import Engine, create_engine
from sqlalchemy.orm import Session, sessionmaker

from src.config import get_settings

SCHEMA_SQL_PATH = Path(__file__).resolve().parent / "schema.sql"

_engine: Engine | None = None
_session_factory: sessionmaker[Session] | None = None


def build_engine(database_url: str | None = None) -> Engine:
    """Create a SQLAlchemy 2.0 engine with connection health pre-ping and pool sizing."""
    url = database_url or get_settings().database_url
    return create_engine(
        url,
        pool_pre_ping=True,
        pool_size=5,
        max_overflow=10,
        connect_args={"connect_timeout": 5},
        future=True,
    )


def get_engine() -> Engine:
    """Return lazily initialized singleton SQLAlchemy engine."""
    global _engine
    if _engine is None:
        _engine = build_engine()
    return _engine


def get_session_factory(engine: Engine | None = None) -> sessionmaker[Session]:
    """Return a configured Session factory."""
    global _session_factory
    if engine is not None:
        return sessionmaker(
            bind=engine, autoflush=False, autocommit=False, expire_on_commit=False
        )
    if _session_factory is None:
        _session_factory = sessionmaker(
            bind=get_engine(), autoflush=False, autocommit=False, expire_on_commit=False
        )
    return _session_factory


def apply_schema(engine: Engine | None = None) -> None:
    """Apply idempotent DDL from `src/db/schema.sql`."""
    target_engine = engine or get_engine()
    sql_script = SCHEMA_SQL_PATH.read_text(encoding="utf-8")
    with target_engine.begin() as conn:
        conn.exec_driver_sql(sql_script)


def get_db() -> Generator[Session, None, None]:
    """FastAPI dependency yielding a transactional database session."""
    session_local = get_session_factory()
    db = session_local()
    try:
        yield db
    finally:
        db.close()
