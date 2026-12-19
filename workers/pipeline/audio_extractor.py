"""
Stage 2 — Audio Extraction
Extract 16 kHz mono WAV from the source video using FFmpeg.
Caches the result so reruns skip the extraction.
"""

from __future__ import annotations

import logging
import subprocess
from pathlib import Path

from sqlalchemy.orm import Session

logger = logging.getLogger(__name__)


def extract_audio(video_id: str, video_path: Path, db: Session) -> Path:
    """
    Extract audio from video_path to a 16 kHz mono WAV file.
    Returns the path to the WAV file.
    """
    from config import settings
    from database import VideoRow

    out_path = settings.uploads_dir / f"{video_id}.wav"

    if out_path.exists():
        logger.info("Audio cache hit: %s", out_path)
        _update_audio_path(db, video_id, out_path)
        return out_path

    logger.info("Extracting audio from %s → %s", video_path, out_path)

    cmd = [
        "ffprobe",
        "-v", "error",
        "-select_streams", "v:0",
        "-show_entries", "stream=width,height,duration",
        "-of", "csv=p=0",
        str(video_path),
    ]
    result = subprocess.run(cmd, capture_output=True, text=True)
    if result.returncode == 0 and result.stdout.strip():
        parts = result.stdout.strip().split(",")
        if len(parts) >= 3:
            width, height = parts[0], parts[1]
            duration = float(parts[2]) if parts[2] else None
            resolution = f"{width}x{height}"
            updates: dict = {"resolution": resolution}
            if duration:
                updates["duration"] = duration
            db.query(VideoRow).filter(VideoRow.id == video_id).update(updates)
            db.commit()

    cmd = [
        "ffmpeg",
        "-y",
        "-i", str(video_path),
        "-vn",                  # no video
        "-ar", "16000",         # 16 kHz
        "-ac", "1",             # mono
        "-f", "wav",
        str(out_path),
    ]
    proc = subprocess.run(cmd, capture_output=True, text=True)
    if proc.returncode != 0:
        raise RuntimeError(f"FFmpeg audio extraction failed:\n{proc.stderr}")

    _update_audio_path(db, video_id, out_path)
    logger.info("Audio extracted: %s", out_path)
    return out_path


def _update_audio_path(db: Session, video_id: str, path: Path) -> None:
    from database import VideoRow

    db.query(VideoRow).filter(VideoRow.id == video_id).update(
        {"audio_path": str(path)}
    )
    db.commit()
