"""Central configuration, storage paths, SSL setup, and logging helpers."""

import logging
import os
from pathlib import Path

import certifi
from dotenv import load_dotenv

# ======================== Project Root & Env Loading ========================

BASE_DIR: Path = Path(__file__).resolve().parent.parent.parent
ENV_FILE: Path = BASE_DIR / ".env"

# override=False preserves OS and pytest monkeypatched env vars.
load_dotenv(
    dotenv_path=ENV_FILE,
    override=False,
)


# ======================== Storage Paths & Defaults ========================

DATA_DIR: Path = BASE_DIR / "data"
UPLOADS_DIR: Path = BASE_DIR / "uploads"
DEFAULT_SQLITE_PATH: Path = DATA_DIR / "wayfareos.db"
DEFAULT_ORIGIN_FALLBACK: str = "DEL"

ENV_KEYS: tuple[str, ...] = (
    "GEMINI_API_KEY",
    "GROQ_API_KEY",
    "AVIATIONSTACK_API_KEY",
    "TAVILY_API_KEY",
    "OPENWEATHER_API_KEY",
    "DATABASE_URL",
)


# ======================== Path & Env Helpers ========================


def ensure_directories(
    data_dir: Path = DATA_DIR,
    uploads_dir: Path = UPLOADS_DIR,
) -> None:
    """Create runtime folders only when called explicitly."""
    for folder in (data_dir, uploads_dir):
        folder.mkdir(
            parents=True,
            exist_ok=True,
        )


def get_default_origin_iata() -> str:
    """Return configured default origin IATA code (fallback: DEL)."""
    raw = os.getenv("DEFAULT_ORIGIN_IATA", "").strip().upper()
    return raw or DEFAULT_ORIGIN_FALLBACK


def get_database_url(sqlite_path: Path = DEFAULT_SQLITE_PATH) -> str:
    """Return PostgreSQL URL if configured, otherwise local SQLite URL."""
    configured = os.getenv("DATABASE_URL", "").strip()
    if configured:
        return configured

    return f"sqlite:///{sqlite_path.as_posix()}"


def get_env_status() -> dict[str, bool]:
    """Return boolean presence of API/DB env vars without exposing values."""
    return {key: bool(os.getenv(key, "").strip()) for key in ENV_KEYS}


# ======================== SSL & Logging Setup ========================


def configure_ssl() -> str:
    """Point SSL env vars to certifi's CA bundle."""
    ca_bundle = certifi.where()
    os.environ["SSL_CERT_FILE"] = ca_bundle
    os.environ["REQUESTS_CA_BUNDLE"] = ca_bundle
    return ca_bundle


def setup_logging(level: int = logging.INFO) -> None:
    """Configure structured console logging instead of print()."""
    logging.basicConfig(
        level=level,
        format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
    )
