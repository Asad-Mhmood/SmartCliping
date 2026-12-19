"""
Planner node — identifies topic boundaries in a transcript window.
"""

from __future__ import annotations

import json
import logging
import uuid
from pathlib import Path
from typing import List

logger = logging.getLogger(__name__)

_PROMPT_PATH = Path(__file__).resolve().parent.parent / "prompts" / "planner.txt"


def run_planner(text: str, start_sec: float, end_sec: float) -> List[dict]:
    """
    Call the LLM to identify topic blocks in a transcript window.
    Returns a list of topic dicts.
    """
    from llm_client import call_llm

    system = _PROMPT_PATH.read_text(encoding="utf-8")
    prompt = (
        f"start_sec: {start_sec}\n"
        f"end_sec: {end_sec}\n\n"
        f"Transcript:\n{text}"
    )

    raw = call_llm(prompt=prompt, system=system, temperature=0.1)

    topics = _parse_response(raw, start_sec, end_sec, text)
    return topics


def _parse_response(
    raw: str,
    start_sec: float,
    end_sec: float,
    full_text: str,
) -> List[dict]:
    """
    Parse the LLM JSON response. Fall back to a single topic block
    if parsing fails so the pipeline never stalls.
    """
    # Strip markdown code fences if present
    cleaned = raw.strip()
    if cleaned.startswith("```"):
        lines = cleaned.split("\n")
        cleaned = "\n".join(lines[1:-1] if lines[-1].strip() == "```" else lines[1:])

    try:
        topics = json.loads(cleaned)
        if not isinstance(topics, list):
            raise ValueError("Expected a JSON array")

        result = []
        for t in topics:
            result.append({
                "id": t.get("id") or uuid.uuid4().hex,
                "start_sec": float(t.get("start_sec", start_sec)),
                "end_sec": float(t.get("end_sec", end_sec)),
                "summary": str(t.get("summary", "")),
                "text": str(t.get("text", "")),
            })
        return result

    except Exception as exc:
        logger.warning("Planner JSON parse failed (%s). Using single-block fallback.", exc)
        return [{
            "id": uuid.uuid4().hex,
            "start_sec": start_sec,
            "end_sec": end_sec,
            "summary": "Transcript window (parse fallback)",
            "text": full_text,
        }]
