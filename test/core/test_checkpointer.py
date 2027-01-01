"""Unit tests for lazy Groq LLM factory and checkpointer helpers."""

import builtins
from pathlib import Path
from typing import Any

import pytest

from wayfareos.core import checkpointer, llm


@pytest.fixture(autouse=True)
def _reset_caches() -> Any:
    """Ensure LLM and checkpointer caches do not leak across tests."""
    llm.reset_llm()
    checkpointer.close_checkpointer()
    yield
    llm.reset_llm()
    checkpointer.close_checkpointer()


def test_get_llm_requires_api_key_and_model(clean_env: pytest.MonkeyPatch) -> None:
    with pytest.raises(ValueError, match="GROQ_API_KEY"):
        llm.get_llm()

    clean_env.setenv("GROQ_API_KEY", "dummy-key")
    with pytest.raises(ValueError, match="GROQ_MODEL"):
        llm.get_llm()

    clean_env.setenv("LLM_PROVIDER", "gemini")
    with pytest.raises(ValueError, match="GEMINI_API_KEY"):
        llm.get_llm()

    clean_env.setenv("GEMINI_API_KEY", "dummy-gemini")
    with pytest.raises(ValueError, match="GEMINI_MODEL"):
        llm.get_llm()


def test_get_llm_provider_auto_detects_and_validates(
    clean_env: pytest.MonkeyPatch,
) -> None:
    assert llm.get_llm_provider() == "groq"

    clean_env.setenv("GEMINI_API_KEY", "dummy-gemini")
    assert llm.get_llm_provider() == "gemini"

    clean_env.setenv("LLM_PROVIDER", "groq")
    assert llm.get_llm_provider() == "groq"

    clean_env.setenv("LLM_PROVIDER", "invalid_provider")
    with pytest.raises(ValueError, match="Unsupported LLM_PROVIDER"):
        llm.get_llm_provider()


def test_get_llm_supports_gemini_and_refreshes_on_change(
    clean_env: pytest.MonkeyPatch,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    created: list[tuple[str, str, int | None]] = []

    class _StubGemini:
        def __init__(
            self,
            model: str,
            google_api_key: str,
            max_output_tokens: int | None = None,
        ) -> None:
            created.append((model, google_api_key, max_output_tokens))

    monkeypatch.setattr(llm, "ChatGoogleGenerativeAI", _StubGemini)
    monkeypatch.setattr(llm, "configure_ssl", lambda: "dummy-ca.pem")

    clean_env.setenv("LLM_PROVIDER", "gemini")
    clean_env.setenv("GEMINI_API_KEY", "gem-key")
    clean_env.setenv("GEMINI_MODEL", "gemini-3.5-flash-lite")

    first = llm.get_llm()
    second = llm.get_llm()
    assert first is second

    clean_env.setenv("GEMINI_MAX_TOKENS", "1024")
    third = llm.get_llm()
    assert third is not first
    assert created == [
        ("gemini-3.5-flash-lite", "gem-key", None),
        ("gemini-3.5-flash-lite", "gem-key", 1024),
    ]


def test_invoke_text_handles_gemini_block_list() -> None:
    class _BlockLLM:
        def invoke(self, messages: list[Any]) -> Any:
            return type(
                "_Resp",
                (),
                {
                    "content": [
                        {
                            "type": "text",
                            "text": "Clean itinerary text",
                            "extras": {"signature": "opaque"},
                        }
                    ]
                },
            )()

    assert llm.invoke_text(_BlockLLM(), "sys", "user") == "Clean itinerary text"


def test_is_rate_limit_error_detects_gemini_quota_exhausted() -> None:
    assert llm.is_rate_limit_error(RuntimeError("429 RESOURCE_EXHAUSTED")) is True
    assert llm.is_rate_limit_error(RuntimeError("plain failure")) is False


def test_get_llm_caches_and_refreshes_on_change(
    clean_env: pytest.MonkeyPatch,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    created: list[tuple[str, str, int | None]] = []

    class _StubChatGroq:
        def __init__(
            self,
            model: str,
            api_key: str,
            max_tokens: int | None = None,
        ) -> None:
            created.append((model, api_key, max_tokens))

    monkeypatch.setattr(llm, "ChatGroq", _StubChatGroq)
    monkeypatch.setattr(llm, "configure_ssl", lambda: "dummy-ca.pem")

    clean_env.setenv("GROQ_API_KEY", "key-1")
    clean_env.setenv("GROQ_MODEL", "model-a")

    first = llm.get_llm()
    second = llm.get_llm()
    assert first is second

    clean_env.setenv("GROQ_MODEL", "model-b")
    clean_env.setenv("GROQ_MAX_TOKENS", "700")
    third = llm.get_llm()
    assert third is not first
    assert created == [
        ("model-a", "key-1", None),
        ("model-b", "key-1", 700),
    ]


def test_get_groq_max_tokens_validates_positive_int(
    clean_env: pytest.MonkeyPatch,
) -> None:
    assert llm.get_groq_max_tokens() is None

    clean_env.setenv("GROQ_MAX_TOKENS", "850")
    assert llm.get_groq_max_tokens() == 850

    clean_env.setenv("GROQ_MAX_TOKENS", "abc")
    with pytest.raises(ValueError, match="positive integer"):
        llm.get_groq_max_tokens()

    clean_env.setenv("GROQ_MAX_TOKENS", "0")
    with pytest.raises(ValueError, match="positive integer"):
        llm.get_groq_max_tokens()


def test_normalize_postgres_url_respects_local_and_existing_sslmode() -> None:
    local_url = "postgresql://user:pass@localhost:5432/wayfareos"
    loopback_url = "postgresql://user:pass@127.0.0.1:5432/wayfareos"
    existing_ssl = "postgresql://user:pass@db.example.com:5432/wayfareos?sslmode=disable"
    remote_url = "postgresql://user:pass@db.example.com:5432/wayfareos"
    remote_with_query = "postgresql://user:pass@db.example.com:5432/wayfareos?connect_timeout=5"

    assert checkpointer.normalize_postgres_url(local_url) == local_url
    assert checkpointer.normalize_postgres_url(loopback_url) == loopback_url
    assert checkpointer.normalize_postgres_url(existing_ssl) == existing_ssl
    assert checkpointer.normalize_postgres_url(remote_url) == f"{remote_url}?sslmode=require"
    assert (
        checkpointer.normalize_postgres_url(remote_with_query)
        == f"{remote_with_query}&sslmode=require"
    )


def test_sqlite_path_from_url_validates_prefix() -> None:
    assert checkpointer.sqlite_path_from_url("sqlite:///tmp/test.db") == Path("tmp/test.db")

    with pytest.raises(ValueError, match="Unsupported SQLite URL"):
        checkpointer.sqlite_path_from_url("postgresql://localhost/db")


def test_create_sqlite_checkpointer_creates_file_and_closes(tmp_path: Path) -> None:
    db_path = tmp_path / "nested" / "wayfareos.db"
    saver, conn = checkpointer.create_sqlite_checkpointer(db_path)
    try:
        assert db_path.is_file()
        assert saver is not None
    finally:
        conn.close()


def test_get_checkpointer_rejects_unknown_scheme() -> None:
    with pytest.raises(ValueError, match="Unsupported DATABASE_URL scheme"):
        checkpointer.get_checkpointer("mysql://user:pass@localhost/db")


def test_create_postgres_checkpointer_raises_helpful_error_when_missing(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    real_import = builtins.__import__

    def fake_import(name: str, *args: Any, **kwargs: Any) -> Any:
        if name == "psycopg" or name.startswith("langgraph.checkpoint.postgres"):
            raise ImportError("mocked missing extra")
        return real_import(name, *args, **kwargs)

    monkeypatch.setattr(builtins, "__import__", fake_import)

    with pytest.raises(RuntimeError, match="uv sync --extra postgres"):
        checkpointer.create_postgres_checkpointer("postgresql://localhost:5432/wayfareos")
