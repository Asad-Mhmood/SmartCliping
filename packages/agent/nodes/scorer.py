"""
Scorer node — assigns rubric scores to a candidate clip transcript.
"""

from __future__ import annotations

import logging
from pathlib import Path

logger = logging.getLogger(__name__)

_PROMPT_PATH = Path(__file__).resolve().parent.parent / "prompts" / "scorer.txt"


def run_scorer(candidate: dict):
    """
    Score a candidate clip.
    Returns a ScorerOutput Pydantic model.
    """
    from llm_client import call_llm
    from schemas.api import ScorerOutput

    system = _PROMPT_PATH.read_text(encoding="utf-8")

    duration = candidate["end_sec"] - candidate["start_sec"]
    prompt = (
        f"candidate_id: {candidate['id']}\n"
        f"duration: {duration:.1f} seconds\n"
        f"start_sec: {candidate['start_sec']}\n"
        f"end_sec: {candidate['end_sec']}\n\n"
        f"Transcript:\n{candidate['text']}"
    )

    result = call_llm(
        prompt=prompt,
        system=system,
        response_model=ScorerOutput,
        temperature=0.1,
    )

    # Ensure candidate_id is correct (LLM might echo it back differently)
    result.candidate_id = candidate["id"]

    logger.info(
        "Scored candidate %s — final=%.2f (hook=%.1f standalone=%.1f)",
        candidate["id"],
        result.final_score,
        result.hook_score,
        result.standalone_score,
    )
    return result
