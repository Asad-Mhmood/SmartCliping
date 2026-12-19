"""
Stage 7 — Ranking and Diversity
Rank by final_score, apply a similarity penalty so the top-N set
does not repeat the same topic. Critic-rejected candidates are excluded.
"""

from __future__ import annotations

import logging
from typing import List

from sqlalchemy.orm import Session

logger = logging.getLogger(__name__)

SIMILARITY_PENALTY = 0.3   # score reduction per already-selected similar topic


def rank_candidates(video_id: str, db: Session) -> List[str]:
    """
    Return an ordered list of candidate IDs (best first).
    Also logs the final ranking to aid debugging.
    """
    from config import settings
    from database import CandidateRow, ScoreRow, TopicRow

    rows = (
        db.query(CandidateRow, ScoreRow)
        .join(ScoreRow, CandidateRow.id == ScoreRow.candidate_id)
        .filter(CandidateRow.video_id == video_id)
        .all()
    )

    # Exclude critic-rejected candidates
    eligible = [
        (c, s) for c, s in rows
        if s.critic_verdict != "reject"
    ]

    if not eligible:
        logger.warning("No eligible candidates after critic filter for video %s", video_id)
        return []

    # Sort by final_score descending
    eligible.sort(key=lambda x: x[1].final_score, reverse=True)

    selected: List[str] = []
    selected_topics: set = set()

    for candidate, score in eligible:
        if len(selected) >= settings.top_n_candidates:
            break

        # Parse topic IDs
        import json
        topic_ids = set(json.loads(candidate.topic_ids_json))

        # Similarity penalty
        overlap = topic_ids & selected_topics
        adjusted_score = score.final_score - SIMILARITY_PENALTY * len(overlap)

        if adjusted_score > 0:
            selected.append(candidate.id)
            selected_topics |= topic_ids
            logger.info(
                "Selected candidate %s  score=%.3f  adjusted=%.3f",
                candidate.id,
                score.final_score,
                adjusted_score,
            )
        else:
            logger.info(
                "Skipped candidate %s  score=%.3f  adjusted=%.3f (too similar)",
                candidate.id,
                score.final_score,
                adjusted_score,
            )

    logger.info("Final ranking for video %s: %s", video_id, selected)
    return selected
