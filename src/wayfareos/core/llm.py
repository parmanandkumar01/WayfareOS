"""Lazy Groq LLM factory, text invocation, and JSON extraction helpers."""

import json
import os
from typing import Any

from groq import RateLimitError
from langchain_core.messages import HumanMessage, SystemMessage
from langchain_groq import ChatGroq

from wayfareos.config import configure_ssl

# ======================== Lazy LLM Cache ========================

_llm_instance: ChatGroq | None = None
_cached_config: tuple[str, str, int | None] | None = None


def get_groq_model() -> str:
    """Return configured Groq model name from GROQ_MODEL."""
    model = os.getenv("GROQ_MODEL", "").strip()
    if not model:
        raise ValueError("GROQ_MODEL is missing. Please set GROQ_MODEL in your .env file.")
    return model


def get_groq_max_tokens() -> int | None:
    """Return optional positive GROQ_MAX_TOKENS override from environment."""
    raw = os.getenv("GROQ_MAX_TOKENS", "").strip()
    if not raw:
        return None

    try:
        value = int(raw)
    except ValueError as exc:
        raise ValueError("GROQ_MAX_TOKENS must be a positive integer.") from exc

    if value <= 0:
        raise ValueError("GROQ_MAX_TOKENS must be a positive integer.")

    return value


def is_rate_limit_error(exc: BaseException) -> bool:
    """Return True when an exception represents a Groq HTTP 429 rate limit."""
    return isinstance(exc, RateLimitError)


def get_llm(
    model: str | None = None,
    max_tokens: int | None = None,
) -> ChatGroq:
    """Return a lazily initialized ChatGroq client keyed by (api_key, model, max_tokens)."""
    global _llm_instance, _cached_config

    api_key = os.getenv("GROQ_API_KEY", "").strip()
    if not api_key:
        raise ValueError("GROQ_API_KEY is missing. Please add it to your .env file.")

    model_name = model.strip() if model else get_groq_model()
    if not model_name:
        raise ValueError("GROQ_MODEL cannot be empty.")

    resolved_max_tokens = max_tokens if max_tokens is not None else get_groq_max_tokens()
    if resolved_max_tokens is not None and resolved_max_tokens <= 0:
        raise ValueError("max_tokens must be a positive integer.")

    cache_key = (api_key, model_name, resolved_max_tokens)
    if _llm_instance is None or _cached_config != cache_key:
        configure_ssl()
        kwargs: dict[str, Any] = {
            "model": model_name,
            "api_key": api_key,
        }
        if resolved_max_tokens is not None:
            kwargs["max_tokens"] = resolved_max_tokens
        _llm_instance = ChatGroq(**kwargs)
        _cached_config = cache_key

    return _llm_instance


def reset_llm() -> None:
    """Clear the cached ChatGroq client (useful in tests)."""
    global _llm_instance, _cached_config
    _llm_instance = None
    _cached_config = None


def invoke_text(
    llm: Any,
    system_prompt: str,
    user_prompt: str,
) -> str:
    """Invoke a chat model with system and user prompts and return plain text."""
    response = llm.invoke(
        [
            SystemMessage(content=system_prompt),
            HumanMessage(content=user_prompt),
        ]
    )
    content = response.content
    return content if isinstance(content, str) else str(content)


def extract_json_object(text: str) -> dict[str, Any]:
    """Extract and parse the first complete JSON object from model output."""
    start = text.find("{")
    end = text.rfind("}")
    if start == -1 or end == -1 or end < start:
        raise ValueError("Model output did not contain a JSON object.")

    parsed = json.loads(text[start : end + 1])
    if not isinstance(parsed, dict):
        raise TypeError("Parsed JSON payload must be an object.")

    return parsed
