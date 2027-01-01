"""Lazy LangGraph checkpointer supporting SQLite (default) and PostgreSQL."""

import logging
import sqlite3
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit

from langgraph.checkpoint.sqlite import SqliteSaver

from wayfareos.config import get_database_url

logger = logging.getLogger(__name__)

# ======================== Constants ========================

LOCAL_POSTGRES_HOSTS: frozenset[str] = frozenset({"localhost", "127.0.0.1", "::1", ""})

# ======================== URL Helpers ========================


def normalize_postgres_url(database_url: str) -> str:
    """Append sslmode=require only for non-local Postgres hosts when unset."""
    parsed = urlsplit(database_url)
    host = (parsed.hostname or "").lower()
    if "sslmode=" in parsed.query or host in LOCAL_POSTGRES_HOSTS:
        return database_url

    separator = "&" if parsed.query else "?"
    return f"{database_url}{separator}sslmode=require"


def sqlite_path_from_url(database_url: str) -> Path:
    """Extract filesystem Path from a sqlite:/// URL."""
    prefix = "sqlite:///"
    if not database_url.startswith(prefix):
        raise ValueError(f"Unsupported SQLite URL format: expected prefix '{prefix}'.")

    raw_path = database_url.removeprefix(prefix).strip()
    if not raw_path:
        raise ValueError("SQLite URL path cannot be empty.")

    return Path(raw_path)


# ======================== Saver Factories ========================


def create_sqlite_checkpointer(db_path: Path) -> tuple[SqliteSaver, sqlite3.Connection]:
    """Create and initialize a thread-safe SQLite checkpointer."""
    db_path.parent.mkdir(
        parents=True,
        exist_ok=True,
    )
    # check_same_thread=False supports Streamlit's rerun thread model.
    conn = sqlite3.connect(
        str(db_path),
        check_same_thread=False,
    )
    saver = SqliteSaver(conn)
    saver.setup()
    return saver, conn


def create_postgres_checkpointer(database_url: str) -> tuple[Any, Any]:
    """Create and initialize an optional PostgreSQL checkpointer."""
    try:
        import psycopg
        from langgraph.checkpoint.postgres import PostgresSaver
        from psycopg.rows import dict_row
    except ImportError as exc:
        raise RuntimeError(
            "PostgreSQL dependencies are missing. Run `uv sync --extra postgres` to enable them."
        ) from exc

    normalized_url = normalize_postgres_url(database_url)
    # Bind Connection[dict[str, Any]] explicitly so psycopg's row_factory type checks cleanly.
    conn = psycopg.Connection[dict[str, Any]].connect(
        normalized_url,
        autocommit=True,
        row_factory=dict_row,
    )
    saver = PostgresSaver(conn)
    saver.setup()
    return saver, conn


# ======================== Lazy Singleton Cache ========================

_checkpointer: Any | None = None
_connection: Any | None = None
_cached_url: str | None = None


def close_checkpointer() -> None:
    """Close and clear any cached checkpointer connection."""
    global _checkpointer, _connection, _cached_url

    conn = _connection
    _checkpointer = None
    _connection = None
    _cached_url = None

    if conn is not None:
        conn.close()


def get_checkpointer(database_url: str | None = None) -> Any:
    """Return a lazily initialized checkpointer for SQLite or PostgreSQL."""
    global _checkpointer, _connection, _cached_url

    resolved_url = (database_url or get_database_url()).strip()
    if _checkpointer is not None and _cached_url == resolved_url:
        return _checkpointer

    close_checkpointer()

    if resolved_url.startswith("sqlite:///"):
        db_path = sqlite_path_from_url(resolved_url)
        saver, conn = create_sqlite_checkpointer(db_path)
        logger.info("Initialized SQLite checkpointer at %s", db_path)
    elif resolved_url.startswith(("postgresql://", "postgres://")):
        saver, conn = create_postgres_checkpointer(resolved_url)
        logger.info("Initialized PostgreSQL checkpointer.")
    else:
        raise ValueError(
            "Unsupported DATABASE_URL scheme. Use sqlite:///..., postgresql://..., or postgres://..."
        )

    _checkpointer = saver
    _connection = conn
    _cached_url = resolved_url
    return saver
