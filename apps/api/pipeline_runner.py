"""
pipeline_runner.py
------------------
Thin orchestrator called by FastAPI background tasks.
It updates video status at each stage so the frontend can poll progress.
Heavy work is delegated to the workers/pipeline package.
"""

from __future__ import annotations

import logging
import sys
from pathlib import Path

# Make workers/pipeline importable when running from apps/api
_root = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(_root / "workers" / "pipeline"))
sys.path.insert(0, str(_root / "packages" / "schemas"))
sys.path.insert(0, str(_root / "packages" / "agent"))

from database import SessionLocal, VideoRow
from schemas import VideoStatus

logger = logging.getLogger(__name__)


def run_pipeline(video_id: str) -> None:
    """Entry point for FastAPI BackgroundTasks."""
    db = SessionLocal()
    try:
        _run(video_id, db)
    except Exception as exc:
        logger.exception("Pipeline failed for video %s: %s", video_id, exc)
        _set_status(db, video_id, VideoStatus.error)
    finally:
        db.close()


def _run(video_id: str, db) -> None:
    from audio_extractor import extract_audio
    from transcriber import transcribe
    from topic_segmenter import segment_topics
    from candidate_generator import generate_candidates
    from scorer import score_candidates
    from ranker import rank_candidates

    video_row = db.query(VideoRow).filter(VideoRow.id == video_id).first()
    if not video_row:
        raise ValueError(f"Video {video_id} not found in DB")

    video_path = _resolve_video_path(video_row)

    # Stage 2: Audio Extraction
    _set_status(db, video_id, VideoStatus.extracting)
    audio_path = extract_audio(video_id, video_path, db)

    # Stage 3: Transcription
    _set_status(db, video_id, VideoStatus.transcribing)
    transcript = transcribe(video_id, audio_path, db)

    # Stage 4+5: Topic Segmentation → Candidate Generation
    _set_status(db, video_id, VideoStatus.segmenting)
    topics = segment_topics(video_id, transcript, db)
    candidates = generate_candidates(video_id, topics, db)

    # Stage 6+7: Scoring + Ranking
    _set_status(db, video_id, VideoStatus.scoring)
    score_candidates(video_id, candidates, db)
    rank_candidates(video_id, db)

    _set_status(db, video_id, VideoStatus.done)
    logger.info("Pipeline complete for video %s", video_id)


def _set_status(db, video_id: str, status: VideoStatus) -> None:
    db.query(VideoRow).filter(VideoRow.id == video_id).update({"status": status})
    db.commit()
    logger.info("Video %s → %s", video_id, status)


def _resolve_video_path(video_row: VideoRow) -> Path:
    from config import settings

    for ext in (".mp4", ".mov"):
        p = settings.uploads_dir / f"{video_row.id}{ext}"
        if p.exists():
            return p
    raise FileNotFoundError(f"No video file found for id {video_row.id}")
