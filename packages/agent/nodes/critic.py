"""
Critic node — decides whether a candidate clip can stand alone.
Runs only on top-K candidates to control LLM cost.
"""

from __future__ import annotations

import json
import logging
from pathlib import Path

logger = logging.getLogger(__name__)

_PROMPT_PATH = Path(__file__).resolve().parent.parent / "prompts" / "critic.txt"


def run_critic(candidate: dict, score_row):
    """
    Critique a shortlisted candidate.
    score_row is an ORM ScoreRow instance.
    Returns a CriticOutput Pydantic model.
    """
    from llm_client import call_llm
    from schemas.api import CriticOutput

    system = _PROMPT_PATH.read_text(encoding="utf-8")

    missing_context = json.loads(score_row.missing_context_json or "[]")

    prompt = (
        f"candidate_id: {candidate['id']}\n"
        f"duration: {candidate['end_sec'] - candidate['start_sec']:.1f} seconds\n\n"
        f"Scorer results:\n"
        f"  hook={score_row.hook:.1f}  context={score_row.context:.1f}  "
        f"payoff={score_row.payoff:.1f}  standalone={score_row.standalone:.1f}  "
        f"final={score_row.final_score:.3f}\n"
        f"  reason: {score_row.reason}\n"
        f"  missing_context: {missing_context}\n\n"
        f"Transcript:\n{candidate['text']}"
    )

    result = call_llm(
        prompt=prompt,
        system=system,
        response_model=CriticOutput,
        temperature=0.1,
    )
    result.candidate_id = candidate["id"]

    logger.info(
        "Critic verdict for %s: %s (confidence=%.2f)",
        candidate["id"],
        result.verdict,
        result.confidence,
    )
    return result
