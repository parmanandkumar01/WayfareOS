"""Shared pytest fixtures for isolated, offline tests."""

import pytest

from wayfareos.config import ENV_KEYS


@pytest.fixture
def clean_env(monkeypatch: pytest.MonkeyPatch) -> pytest.MonkeyPatch:
    """Remove project env keys so tests never depend on local .env values."""
    for key in (
        *ENV_KEYS,
        "DEFAULT_ORIGIN_IATA",
        "LLM_PROVIDER",
        "GEMINI_MODEL",
        "GEMINI_MAX_TOKENS",
        "GROQ_MODEL",
        "GROQ_MAX_TOKENS",
    ):
        monkeypatch.delenv(key, raising=False)
    return monkeypatch
