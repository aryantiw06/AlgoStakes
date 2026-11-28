"""Database connection and session factory using SQLAlchemy 2.0 with SQLite WAL mode."""
import os
import sqlite3
from pathlib import Path
from sqlalchemy.ext.asyncio import create_async_engine, async_sessionmaker, AsyncSession
from sqlalchemy.orm import DeclarativeBase
from sqlalchemy import event
from backend.app.core.config import get_settings

settings = get_settings()

# Ensure local storage directory exists
storage_dir = Path("backend/app/storage")
storage_dir.mkdir(parents=True, exist_ok=True)


# `create_all` does not alter pre-existing tables. Apply the small additive
# schema changes required by the staking reconciliation fix at import time so
# both the running app and the test client see the same schema.
_ADDITIVE_COLUMNS = {
    "user_stakes": {"last_claim_timestamp": "INTEGER"},
    "forecasts": {"expected_move_pct": "FLOAT DEFAULT 0.0"},
}


def _ensure_sqlite_columns() -> None:
    url = settings.DATABASE_URL
    if not url.startswith("sqlite") or "///" not in url:
        return
    db_path = url.split("///", 1)[1]
    if not db_path or db_path.startswith(":memory:"):
        return
    conn = sqlite3.connect(db_path)
    try:
        for table, columns in _ADDITIVE_COLUMNS.items():
            exists = conn.execute(
                "SELECT 1 FROM sqlite_master WHERE type='table' AND name=?", (table,)
            ).fetchone()
            if not exists:
                continue
            present = {row[1] for row in conn.execute(f"PRAGMA table_info({table})")}
            for column, sql_type in columns.items():
                if column not in present:
                    conn.execute(f"ALTER TABLE {table} ADD COLUMN {column} {sql_type}")
        conn.commit()
    finally:
        conn.close()


_ensure_sqlite_columns()

# Create Async Engine
engine = create_async_engine(
    settings.DATABASE_URL,
    echo=False,
    connect_args={"check_same_thread": False}
)


# SQLite PRAGMA configuration on connect: WAL mode and Foreign Keys
@event.listens_for(engine.sync_engine, "connect")
def set_sqlite_pragma(dbapi_connection, connection_record):
    cursor = dbapi_connection.cursor()
    cursor.execute("PRAGMA journal_mode=WAL")
    cursor.execute("PRAGMA synchronous=NORMAL")
    cursor.execute("PRAGMA foreign_keys=ON")
    cursor.close()


# Async Session Factory
AsyncSessionLocal = async_sessionmaker(
    bind=engine,
    class_=AsyncSession,
    expire_on_commit=False,
    autocommit=False,
    autoflush=False
)


class Base(DeclarativeBase):
    """SQLAlchemy Declarative Base class."""
    pass


async def get_db():
    """Dependency for obtaining an asynchronous database session."""
    async with AsyncSessionLocal() as session:
        try:
            yield session
            await session.commit()
        except Exception:
            await session.rollback()
            raise
        finally:
            await session.close()
