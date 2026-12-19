"""
Stage 6 — Scoring + Critic
Score every candidate with the LangGraph scorer node.
Run the critic only on the top-K candidates to control cost.
"""

from __future__ import annotations

import json
import logging
import uuid
from typing import List

from sqlalchemy.orm import Session

logger = logging.getLogger(__name__)


def score_candidates(video_id: str, candidates: List[dict], db: Session) -> None:
    """Score all candidates and persist ScoreRows."""
    from config import settings
    from database import ScoreRow
    from agent.nodes.scorer import run_scorer
    from agent.nodes.critic import run_critic

    for candidate in candidates:
        # Skip if already scored
        existing = db.query(ScoreRow).filter(ScoreRow.candidate_id == candidate["id"]).first()
        if existing:
            logger.info("Score cache hit for candidate %s", candidate["id"])
            continue

        logger.info("Scoring candidate %s", candidate["id"])
        scorer_result = run_scorer(candidate)

        final_score = (
            0.30 * scorer_result.standalone_score
            + 0.25 * scorer_result.hook_score
            + 0.20 * scorer_result.payoff_score
            + 0.15 * scorer_result.context_score
            + 0.10 * scorer_result.value_score
        )

        score_row = ScoreRow(
            id=uuid.uuid4().hex,
            candidate_id=candidate["id"],
            hook=scorer_result.hook_score,
            context=scorer_result.context_score,
            payoff=scorer_result.payoff_score,
            standalone=scorer_result.standalone_score,
            value=scorer_result.value_score,
            virality=scorer_result.virality_score,
            final_score=round(final_score, 4),
            reason=scorer_result.reason,
            missing_context_json=json.dumps(scorer_result.missing_context),
        )
        db.add(score_row)
        db.commit()

    # --- Critic pass on top-K candidates ---
    from database import ScoreRow as SR

    top_scores = (
        db.query(SR)
        .join(SR.__table__.alias(), False)
        .filter(SR.candidate_id.in_([c["id"] for c in candidates]))
        .order_by(SR.final_score.desc())
        .limit(settings.critic_top_k)
        .all()
    )

    for score_row in top_scores:
        if score_row.critic_verdict is not None:
            continue  # already critiqued

        candidate = next(
            (c for c in candidates if c["id"] == score_row.candidate_id), None
        )
        if not candidate:
            continue

        logger.info("Critiquing candidate %s", candidate["id"])
        critic_result = run_critic(candidate, score_row)

        db.query(SR).filter(SR.id == score_row.id).update({
            "critic_verdict": critic_result.verdict,
            "critic_reason": critic_result.reason,
            "critic_confidence": critic_result.confidence,
        })
        db.commit()

    logger.info("Scoring and critique complete for video %s", video_id)
