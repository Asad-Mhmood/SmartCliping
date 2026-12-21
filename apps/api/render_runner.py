"""
render_runner.py
----------------
Called by FastAPI background tasks to render an approved candidate clip.
"""

from __future__ import annotations

import logging
import sys
from pathlib import Path

_root = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(_root / "workers" / "pipeline"))
sys.path.insert(0, str(_root / "packages" / "schemas"))

from database import CandidateRow, RenderRow, SessionLocal, VideoRow
from schemas import RenderStatus

logger = logging.getLogger(__name__)


def run_render(render_id: str) -> None:
    db = SessionLocal()
    try:
        _render(render_id, db)
    except Exception as exc:
        logger.exception("Render failed for render_id %s: %s", render_id, exc)
        db.query(RenderRow).filter(RenderRow.id == render_id).update(
            {"status": RenderStatus.error}
        )
        db.commit()
    finally:
        db.close()


def _render(render_id: str, db) -> None:
    from renderer import render_clip

    render_row = db.query(RenderRow).filter(RenderRow.id == render_id).first()
    if not render_row:
        raise ValueError(f"Render {render_id} not found")

    candidate = (
        db.query(CandidateRow)
        .filter(CandidateRow.id == render_row.candidate_id)
        .first()
    )

    db.query(RenderRow).filter(RenderRow.id == render_id).update(
        {"status": RenderStatus.rendering}
    )
    db.commit()

    # Resolve source video path
    video_row = db.query(VideoRow).filter(VideoRow.id == candidate.video_id).first()
    from pipeline_runner import _resolve_video_path
    video_path = _resolve_video_path(video_row)

    output_path = render_clip(
        render_id=render_id,
        candidate_id=candidate.id,
        video_id=candidate.video_id,
        video_path=video_path,
        start_sec=candidate.start_sec,
        end_sec=candidate.end_sec,
        caption_style=render_row.caption_style,
        db=db,
    )

    db.query(RenderRow).filter(RenderRow.id == render_id).update(
        {"status": RenderStatus.done, "file_path": str(output_path)}
    )
    db.commit()
    logger.info("Render complete: %s → %s", render_id, output_path)
