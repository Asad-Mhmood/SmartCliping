"""
Stage 5 — Candidate Generation
Create clip candidates from topic blocks. Each candidate is either
one topic block or two adjacent blocks when an idea resolves in the second.
Duration constraints: 20s minimum, 180s maximum, targeting ~60s.
"""

from __future__ import annotations

import json
import logging
import uuid
from typing import List

from sqlalchemy.orm import Session

logger = logging.getLogger(__name__)


def generate_candidates(video_id: str, topics: List[dict], db: Session) -> List[dict]:
    """
    Build candidates from topic blocks and persist them.
    Returns a list of candidate dicts.
    """
    from config import settings
    from database import CandidateRow

    # Cache check
    from database import CandidateRow as CR

    existing = db.query(CR).filter(CR.video_id == video_id).all()
    if existing:
        logger.info("Candidate cache hit for video %s (%d candidates)", video_id, len(existing))
        return [_row_to_dict(r) for r in existing]

    candidates = []

    for i, topic in enumerate(topics):
        duration = topic["end_sec"] - topic["start_sec"]

        # Single-block candidate
        if settings.candidate_min_sec <= duration <= settings.candidate_max_sec:
            candidates.append(_make_candidate(video_id, topic["start_sec"], topic["end_sec"],
                                               topic["text"], [topic["id"]]))

        # Two-block candidate: when single block is too short, merge with next
        if (
            duration < settings.candidate_target_sec
            and i + 1 < len(topics)
        ):
            next_topic = topics[i + 1]
            merged_duration = next_topic["end_sec"] - topic["start_sec"]
            if settings.candidate_min_sec <= merged_duration <= settings.candidate_max_sec:
                merged_text = topic["text"] + " " + next_topic["text"]
                candidates.append(
                    _make_candidate(
                        video_id,
                        topic["start_sec"],
                        next_topic["end_sec"],
                        merged_text,
                        [topic["id"], next_topic["id"]],
                    )
                )

    # Deduplicate overlapping candidates
    candidates = _deduplicate(candidates)

    # Persist
    for c in candidates:
        row = CandidateRow(
            id=c["id"],
            video_id=c["video_id"],
            start_sec=c["start_sec"],
            end_sec=c["end_sec"],
            text=c["text"],
            topic_ids_json=json.dumps(c["topic_ids"]),
            status="pending",
        )
        db.add(row)
    db.commit()

    logger.info("Generated %d candidates for video %s", len(candidates), video_id)
    return candidates


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _make_candidate(
    video_id: str,
    start_sec: float,
    end_sec: float,
    text: str,
    topic_ids: List[str],
) -> dict:
    return {
        "id": uuid.uuid4().hex,
        "video_id": video_id,
        "start_sec": round(start_sec, 3),
        "end_sec": round(end_sec, 3),
        "text": text.strip(),
        "topic_ids": topic_ids,
    }


def _deduplicate(candidates: List[dict]) -> List[dict]:
    """Remove candidates with more than 80% overlap with an earlier candidate."""
    unique = []
    for c in candidates:
        overlap = False
        for u in unique:
            o = min(c["end_sec"], u["end_sec"]) - max(c["start_sec"], u["start_sec"])
            dur = c["end_sec"] - c["start_sec"]
            if dur > 0 and o / dur > 0.8:
                overlap = True
                break
        if not overlap:
            unique.append(c)
    return unique


def _row_to_dict(row) -> dict:
    return {
        "id": row.id,
        "video_id": row.video_id,
        "start_sec": row.start_sec,
        "end_sec": row.end_sec,
        "text": row.text,
        "topic_ids": json.loads(row.topic_ids_json),
    }
