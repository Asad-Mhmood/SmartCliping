"""
Stage 3 — Transcription
Run faster-whisper on the extracted audio. Store word-level segments.
Results are cached in the DB so reruns are free.
"""

from __future__ import annotations

import json
import logging
import uuid
from pathlib import Path
from typing import List

from sqlalchemy.orm import Session

logger = logging.getLogger(__name__)


def transcribe(video_id: str, audio_path: Path, db: Session) -> List[dict]:
    """
    Transcribe audio_path and persist the result.
    Returns a list of segment dicts: {start, end, text, confidence}.
    """
    from database import TranscriptRow

    # Cache check
    existing = db.query(TranscriptRow).filter(TranscriptRow.video_id == video_id).first()
    if existing:
        logger.info("Transcript cache hit for video %s", video_id)
        return json.loads(existing.segments_json)

    logger.info("Transcribing %s ...", audio_path)
    segments, language = _run_whisper(audio_path)

    transcript_id = uuid.uuid4().hex
    row = TranscriptRow(
        id=transcript_id,
        video_id=video_id,
        language=language,
        segments_json=json.dumps(segments),
        created_at=_now_iso(),
    )
    db.add(row)
    db.commit()
    logger.info("Transcription done: %d segments, language=%s", len(segments), language)
    return segments


def _run_whisper(audio_path: Path) -> tuple[list, str]:
    from faster_whisper import WhisperModel
    from config import settings

    model = WhisperModel(
        settings.whisper_model_size,
        device=settings.whisper_device,
        compute_type=settings.whisper_compute_type,
    )

    segs, info = model.transcribe(
        str(audio_path),
        word_timestamps=True,
        vad_filter=True,
    )

    segments = []
    for seg in segs:
        # Use word-level timestamps when available
        if seg.words:
            for word in seg.words:
                segments.append({
                    "start": round(word.start, 3),
                    "end": round(word.end, 3),
                    "text": word.word,
                    "confidence": round(word.probability, 3),
                })
        else:
            segments.append({
                "start": round(seg.start, 3),
                "end": round(seg.end, 3),
                "text": seg.text.strip(),
                "confidence": round(getattr(seg, "avg_logprob", 0.0), 3),
            })

    language = info.language if hasattr(info, "language") else "en"
    return segments, language


def _now_iso() -> str:
    from datetime import datetime, timezone
    return datetime.now(timezone.utc).isoformat()
