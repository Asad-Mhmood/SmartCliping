"""
Ranker node — selects the final diverse set of candidates.
Called after scoring and critique are complete.
This is a pure-Python node; no LLM call needed.
"""

from __future__ import annotations

import logging
from typing import List

logger = logging.getLogger(__name__)


def run_ranker(candidates_with_scores: List[dict], top_n: int = 5) -> List[dict]:
    """
    Rank candidates by final_score, applying a diversity penalty for
    topics that are already represented in the selected set.

    candidates_with_scores: list of dicts with keys:
      id, final_score, topic_ids, critic_verdict

    Returns the ranked list (best first), filtered to top_n.
    """
    SIMILARITY_PENALTY = 0.3

    eligible = [
        c for c in candidates_with_scores
        if c.get("critic_verdict") != "reject"
    ]
    eligible.sort(key=lambda c: c["final_score"], reverse=True)

    selected = []
    covered_topics: set = set()

    for c in eligible:
        if len(selected) >= top_n:
            break
        topic_ids = set(c.get("topic_ids", []))
        overlap = topic_ids & covered_topics
        adjusted = c["final_score"] - SIMILARITY_PENALTY * len(overlap)

        if adjusted > 0:
            selected.append({**c, "adjusted_score": round(adjusted, 4)})
            covered_topics |= topic_ids

    logger.info("Ranker selected %d / %d candidates", len(selected), len(eligible))
    return selected
