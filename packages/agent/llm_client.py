"""
llm_client.py
-------------
Thin wrapper around OpenAI API (works with OpenAI, Groq, and OpenAI-compatible APIs).
Provides a single call_llm() function used by all agent nodes.
Every call is logged to data/llm_logs/ for debugging and evaluation.
"""

from __future__ import annotations

import json
import logging
import os
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Optional, Type

from openai import OpenAI
from pydantic import BaseModel

logger = logging.getLogger(__name__)

_LOG_DIR = Path(__file__).resolve().parent.parent.parent / "data" / "llm_logs"
_LOG_DIR.mkdir(parents=True, exist_ok=True)


def call_llm(
    prompt: str,
    system: str = "",
    response_model: Optional[Type[BaseModel]] = None,
    temperature: Optional[float] = None,
    max_tokens: Optional[int] = None,
) -> Any:
    """
    Call the configured LLM via OpenAI-compatible API.

    If response_model is provided, the response is parsed into that Pydantic model
    using JSON mode. Returns the model instance on success.
    Without response_model, returns the raw text string.
    """
    from config import settings

    # Determine API endpoint and key based on model prefix
    model = settings.llm_model
    
    if model.startswith("gpt-"):
        # OpenAI
        client = OpenAI(api_key=settings.openai_api_key or os.getenv("OPENAI_API_KEY"))
    elif model.startswith("groq/"):
        # Groq
        model = model.replace("groq/", "")
        client = OpenAI(
            api_key=settings.groq_api_key or os.getenv("GROQ_API_KEY"),
            base_url="https://api.groq.com/openai/v1",
        )
    elif model.startswith("gemini"):
        # Google AI Studio via OpenAI compatibility
        # Note: Google's OpenAI compatibility is limited; consider using google-generativeai directly
        # For now, we'll use a basic approach
        logger.warning("Gemini models work best with direct google-generativeai library. Using basic OpenAI compat.")
        client = OpenAI(
            api_key=settings.google_api_key or os.getenv("GOOGLE_API_KEY"),
            base_url="https://generativelanguage.googleapis.com/v1beta/openai/",
        )
        # Normalize model name
        if model == "gemini/gemini-1.5-flash":
            model = "gemini-1.5-flash"
    else:
        # Default to OpenAI
        client = OpenAI(api_key=settings.openai_api_key or os.getenv("OPENAI_API_KEY"))

    messages = []
    if system:
        messages.append({"role": "system", "content": system})
    messages.append({"role": "user", "content": prompt})

    kwargs: dict = {
        "model": model,
        "messages": messages,
        "temperature": temperature if temperature is not None else settings.llm_temperature,
        "max_tokens": max_tokens if max_tokens is not None else settings.llm_max_tokens,
    }

    if response_model is not None:
        kwargs["response_format"] = {"type": "json_object"}

    call_id = uuid.uuid4().hex[:8]
    logger.info("[LLM %s] model=%s prompt_len=%d", call_id, model, len(prompt))

    try:
        response = client.chat.completions.create(**kwargs)
        raw_text = response.choices[0].message.content or ""
    except Exception as exc:
        logger.error("[LLM %s] API call failed: %s", call_id, exc)
        raise

    _log_call(call_id, messages, raw_text, model)

    if response_model is None:
        return raw_text

    # Parse JSON into the Pydantic model
    try:
        data = json.loads(raw_text)
        return response_model.model_validate(data)
    except Exception as exc:
        logger.error("[LLM %s] JSON parse failed: %s\nRaw: %s", call_id, exc, raw_text[:500])
        raise ValueError(f"LLM returned invalid JSON for {response_model.__name__}: {exc}") from exc


def _log_call(call_id: str, messages: list, response: str, model: str) -> None:
    log_path = _LOG_DIR / f"{datetime.now(timezone.utc).strftime('%Y%m%d')}_{call_id}.json"
    try:
        with open(log_path, "w", encoding="utf-8") as f:
            json.dump({
                "call_id": call_id,
                "model": model,
                "timestamp": datetime.now(timezone.utc).isoformat(),
                "messages": messages,
                "response": response,
            }, f, indent=2, ensure_ascii=False)
    except Exception as exc:
        logger.warning("Could not write LLM log: %s", exc)
