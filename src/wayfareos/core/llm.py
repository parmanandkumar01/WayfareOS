"""Lazy multi-provider LLM factory (Gemini and Groq) with text/JSON helpers."""

import json
import os
from typing import Any

from groq import RateLimitError as GroqRateLimitError
from langchain_core.messages import HumanMessage, SystemMessage
from langchain_google_genai import ChatGoogleGenerativeAI
from langchain_groq import ChatGroq

from wayfareos.config import configure_ssl

# ======================== Constants & Cache ========================

SUPPORTED_PROVIDERS: tuple[str, ...] = ("gemini", "groq")

_llm_instance: Any | None = None
_cached_config: tuple[str, str, str, int | None] | None = None


# ======================== Env Config Helpers ========================


def _parse_positive_int_env(env_name: str) -> int | None:
    """Read an optional positive integer environment variable."""
    raw = os.getenv(env_name, "").strip()
    if not raw:
        return None

    try:
        value = int(raw)
    except ValueError as exc:
        raise ValueError(f"{env_name} must be a positive integer.") from exc

    if value <= 0:
        raise ValueError(f"{env_name} must be a positive integer.")

    return value


def get_llm_provider() -> str:
    """Resolve active LLM provider ('gemini' or 'groq')."""
    configured = os.getenv("LLM_PROVIDER", "").strip().lower()
    if configured:
        if configured not in SUPPORTED_PROVIDERS:
            allowed = ", ".join(SUPPORTED_PROVIDERS)
            raise ValueError(f"Unsupported LLM_PROVIDER '{configured}'. Use one of: {allowed}.")
        return configured

    if os.getenv("GEMINI_API_KEY", "").strip():
        return "gemini"
    return "groq"


def get_groq_model() -> str:
    """Return configured Groq model name from GROQ_MODEL."""
    model = os.getenv("GROQ_MODEL", "").strip()
    if not model:
        raise ValueError("GROQ_MODEL is missing. Please set GROQ_MODEL in your .env file.")
    return model


def get_groq_max_tokens() -> int | None:
    """Return optional positive GROQ_MAX_TOKENS override from environment."""
    return _parse_positive_int_env("GROQ_MAX_TOKENS")


def get_gemini_model() -> str:
    """Return configured Gemini model name from GEMINI_MODEL."""
    model = os.getenv("GEMINI_MODEL", "").strip()
    if not model:
        raise ValueError("GEMINI_MODEL is missing. Please set GEMINI_MODEL in your .env file.")
    return model


def get_gemini_max_tokens() -> int | None:
    """Return optional positive GEMINI_MAX_TOKENS override from environment."""
    return _parse_positive_int_env("GEMINI_MAX_TOKENS")


def is_rate_limit_error(exc: BaseException) -> bool:
    """Return True when an exception indicates provider HTTP 429 / quota exhaustion."""
    if isinstance(exc, GroqRateLimitError):
        return True

    text = str(exc).upper()
    status_code = getattr(exc, "code", None) or getattr(exc, "status_code", None)
    return status_code == 429 or "RESOURCE_EXHAUSTED" in text or "429" in text


# ======================== Lazy LLM Factory ========================


def get_llm(
    model: str | None = None,
    max_tokens: int | None = None,
    provider: str | None = None,
) -> Any:
    """Return a lazily initialized Gemini or Groq chat model."""
    global _llm_instance, _cached_config

    active_provider = provider.strip().lower() if provider else get_llm_provider()
    if active_provider not in SUPPORTED_PROVIDERS:
        allowed = ", ".join(SUPPORTED_PROVIDERS)
        raise ValueError(f"Unsupported LLM_PROVIDER '{active_provider}'. Use one of: {allowed}.")

    if active_provider == "gemini":
        api_key = os.getenv("GEMINI_API_KEY", "").strip()
        if not api_key:
            raise ValueError("GEMINI_API_KEY is missing. Please add it to your .env file.")
        model_name = model.strip() if model else get_gemini_model()
        resolved_max_tokens = max_tokens if max_tokens is not None else get_gemini_max_tokens()
    else:
        api_key = os.getenv("GROQ_API_KEY", "").strip()
        if not api_key:
            raise ValueError("GROQ_API_KEY is missing. Please add it to your .env file.")
        model_name = model.strip() if model else get_groq_model()
        resolved_max_tokens = max_tokens if max_tokens is not None else get_groq_max_tokens()

    if not model_name:
        raise ValueError(f"{active_provider.upper()}_MODEL cannot be empty.")
    if resolved_max_tokens is not None and resolved_max_tokens <= 0:
        raise ValueError("max_tokens must be a positive integer.")

    cache_key = (active_provider, api_key, model_name, resolved_max_tokens)
    if _llm_instance is None or _cached_config != cache_key:
        configure_ssl()
        if active_provider == "gemini":
            _llm_instance = ChatGoogleGenerativeAI(
                model=model_name,
                google_api_key=api_key,
                **(
                    {"max_output_tokens": resolved_max_tokens}
                    if resolved_max_tokens is not None
                    else {}
                ),
            )
        elif resolved_max_tokens is not None:
            _llm_instance = ChatGroq(
                model=model_name,
                api_key=api_key,
                max_tokens=resolved_max_tokens,
            )
        else:
            _llm_instance = ChatGroq(
                model=model_name,
                api_key=api_key,
            )
        _cached_config = cache_key

    return _llm_instance


def reset_llm() -> None:
    """Clear the cached chat model client (useful in tests)."""
    global _llm_instance, _cached_config
    _llm_instance = None
    _cached_config = None


# ======================== Invocation & Parsing Helpers ========================


def _extract_content_text(content: Any) -> str:
    """Normalize string or Gemini 3.x block-list message content to plain text."""
    if isinstance(content, str):
        return content

    if isinstance(content, list):
        parts: list[str] = []
        for item in content:
            if isinstance(item, str):
                parts.append(item)
            elif isinstance(item, dict) and item.get("type") == "text":
                text_value = item.get("text")
                if isinstance(text_value, str):
                    parts.append(text_value)
        return "\n".join(parts) if parts else ""

    return str(content)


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
    return _extract_content_text(response.content)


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
