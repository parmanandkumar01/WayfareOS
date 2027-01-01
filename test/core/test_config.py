"""Unit tests for wayfareos.config helpers."""

from pathlib import Path

import pytest

from wayfareos import config


def test_base_dir_points_to_project_root() -> None:
    """BASE_DIR should contain pyproject.toml."""
    assert (config.BASE_DIR / "pyproject.toml").is_file()


def test_ensure_directories_creates_folders_idempotently(tmp_path: Path) -> None:
    """ensure_directories should create missing folders and allow re-runs."""
    data_dir = tmp_path / "data"
    uploads_dir = tmp_path / "uploads"

    config.ensure_directories(
        data_dir=data_dir,
        uploads_dir=uploads_dir,
    )
    config.ensure_directories(
        data_dir=data_dir,
        uploads_dir=uploads_dir,
    )

    assert data_dir.is_dir()
    assert uploads_dir.is_dir()


def test_get_default_origin_iata_uses_fallback_and_env(
    clean_env: pytest.MonkeyPatch,
) -> None:
    """Origin IATA defaults to DEL and normalizes custom values."""
    assert config.get_default_origin_iata() == "DEL"

    clean_env.setenv("DEFAULT_ORIGIN_IATA", "  bom ")
    assert config.get_default_origin_iata() == "BOM"


def test_get_database_url_prefers_env_else_sqlite(
    clean_env: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    """DATABASE_URL overrides default local SQLite path."""
    sqlite_path = tmp_path / "test.db"
    expected = f"sqlite:///{sqlite_path.as_posix()}"
    assert config.get_database_url(sqlite_path=sqlite_path) == expected

    custom_url = "postgresql://user:pass@localhost:5432/wayfareos"
    clean_env.setenv("DATABASE_URL", custom_url)
    assert config.get_database_url(sqlite_path=sqlite_path) == custom_url


def test_get_env_status_returns_booleans_only(
    clean_env: pytest.MonkeyPatch,
) -> None:
    """Env status exposes only presence flags, never secret strings."""
    clean_env.setenv("GROQ_API_KEY", "dummy-test-value")

    status = config.get_env_status()

    assert set(status.keys()) == set(config.ENV_KEYS)
    assert all(isinstance(flag, bool) for flag in status.values())
    assert status["GROQ_API_KEY"] is True
    assert status["TAVILY_API_KEY"] is False


def test_configure_ssl_sets_certifi_bundle(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """configure_ssl sets both SSL env vars to an existing CA bundle file."""
    monkeypatch.delenv("SSL_CERT_FILE", raising=False)
    monkeypatch.delenv("REQUESTS_CA_BUNDLE", raising=False)

    ca_bundle = config.configure_ssl()

    assert Path(ca_bundle).is_file()
    assert config.os.environ["SSL_CERT_FILE"] == ca_bundle
    assert config.os.environ["REQUESTS_CA_BUNDLE"] == ca_bundle
