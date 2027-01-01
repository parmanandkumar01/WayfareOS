"""Lazy Groq LLM factory and text invocation helper."""

import os
from typing import Any

from langchain_core.messages import HumanMessage, SystemMessage
from langchain_groq import ChatGroq

from wayfareos.config import configure_ssl

# ======================== Lazy LLM Cache ========================

_llm_instance: ChatGroq | None = None
_cached_config: tuple[str, str] | None = None


def get_groq_model() -> str:
    """Return configured Groq model name from GROQ_MODEL."""
    model = os.getenv("GROQ_MODEL", "").strip()
    if not model:
        raise ValueError("GROQ_MODEL is missing. Please set GROQ_MODEL in your .env file.")
    return model


def get_llm(model: str | None = None) -> ChatGroq:
    """Return a lazily initialized ChatGroq client keyed by (api_key, model)."""
    global _llm_instance, _cached_config

    api_key = os.getenv("GROQ_API_KEY", "").strip()
    if not api_key:
        raise ValueError("GROQ_API_KEY is missing. Please add it to your .env file.")

    model_name = model.strip() if model else get_groq_model()
    if not model_name:
        raise ValueError("GROQ_MODEL cannot be empty.")

    cache_key = (api_key, model_name)
    if _llm_instance is None or _cached_config != cache_key:
        configure_ssl()
        _llm_instance = ChatGroq(
            model=model_name,
            api_key=api_key,
        )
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
