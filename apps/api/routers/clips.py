"""
/clips routes — download rendered clips and optional YouTube publishing.
"""

from __future__ import annotations

from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from config import settings
from database import RenderRow, get_db
from schemas import RenderStatus, JobResponse

router = APIRouter(prefix="/clips", tags=["clips"])


# ---------------------------------------------------------------------------
# GET /clips/{render_id}/download
# ---------------------------------------------------------------------------

@router.get("/{render_id}/download")
def download_clip(render_id: str, db: Session = Depends(get_db)):
    row = _get_render_or_404(render_id, db)

    if row.status != RenderStatus.done:
        raise HTTPException(409, f"Render not ready. Current status: '{row.status}'.")

    path = Path(row.file_path)
    if not path.exists():
        raise HTTPException(500, "Rendered file missing from disk. Contact support.")

    return FileResponse(
        path=str(path),
        media_type="video/mp4",
        filename=path.name,
    )


# ---------------------------------------------------------------------------
# GET /clips/{render_id}  — status check
# ---------------------------------------------------------------------------

@router.get("/{render_id}")
def get_render_status(render_id: str, db: Session = Depends(get_db)):
    row = _get_render_or_404(render_id, db)
    return {
        "id": row.id,
        "candidate_id": row.candidate_id,
        "status": row.status,
        "caption_style": row.caption_style,
        "file_path": row.file_path,
        "created_at": row.created_at,
    }


# ---------------------------------------------------------------------------
# POST /clips/{render_id}/publish/youtube  (feature-flagged)
# ---------------------------------------------------------------------------

@router.post("/{render_id}/publish/youtube", response_model=JobResponse)
def publish_to_youtube(render_id: str, db: Session = Depends(get_db)):
    if not settings.enable_youtube_publishing:
        raise HTTPException(
            501,
            "YouTube publishing is disabled. "
            "Set ENABLE_YOUTUBE_PUBLISHING=true in .env to enable it.",
        )

    row = _get_render_or_404(render_id, db)
    if row.status != RenderStatus.done:
        raise HTTPException(409, f"Render not ready. Current status: '{row.status}'.")

    # Import only when the feature is enabled
    from youtube_publisher import publish_clip

    job_id = publish_clip(render_id, row.file_path)

    return JobResponse(
        job_id=job_id,
        status="queued",
        message="YouTube upload started.",
    )


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _get_render_or_404(render_id: str, db: Session) -> RenderRow:
    row = db.query(RenderRow).filter(RenderRow.id == render_id).first()
    if not row:
        raise HTTPException(404, f"Render '{render_id}' not found.")
    return row
