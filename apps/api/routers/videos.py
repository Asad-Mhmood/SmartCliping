"""
/videos routes — upload, status, process trigger, candidate listing.
"""

from __future__ import annotations

import json
import uuid
from pathlib import Path

import aiofiles
from fastapi import APIRouter, BackgroundTasks, Depends, File, HTTPException, UploadFile
from sqlalchemy.orm import Session

from config import settings
from database import (
    CandidateRow,
    ScoreRow,
    VideoRow,
    get_db,
    json_loads,
    now_iso,
)

# Schemas live two levels up in packages/schemas; we import via sys.path set in main.py
from schemas import (
    ApproveRequest,
    CandidateListResponse,
    CandidateResponse,
    CandidateStatus,
    JobResponse,
    ScoreRecord,
    VideoStatus,
    VideoStatusResponse,
    VideoUploadResponse,
)

router = APIRouter(prefix="/videos", tags=["videos"])

ALLOWED_EXTENSIONS = {".mp4", ".mov"}
MAX_FILE_SIZE_BYTES = 4 * 1024 * 1024 * 1024  # 4 GB


# ---------------------------------------------------------------------------
# POST /videos  — upload
# ---------------------------------------------------------------------------

@router.post("", response_model=VideoUploadResponse, status_code=201)
async def upload_video(file: UploadFile = File(...), db: Session = Depends(get_db)):
    suffix = Path(file.filename).suffix.lower()
    if suffix not in ALLOWED_EXTENSIONS:
        raise HTTPException(400, f"Unsupported file type '{suffix}'. Accepted: {ALLOWED_EXTENSIONS}")

    video_id = uuid.uuid4().hex
    dest = settings.uploads_dir / f"{video_id}{suffix}"
    settings.uploads_dir.mkdir(parents=True, exist_ok=True)

    async with aiofiles.open(dest, "wb") as out:
        while chunk := await file.read(1024 * 1024):  # 1 MB chunks
            await out.write(chunk)

    row = VideoRow(
        id=video_id,
        filename=file.filename,
        status=VideoStatus.uploaded,
        created_at=now_iso(),
    )
    db.add(row)
    db.commit()
    db.refresh(row)

    return VideoUploadResponse(id=row.id, filename=row.filename, status=row.status)


# ---------------------------------------------------------------------------
# GET /videos/{id}  — status
# ---------------------------------------------------------------------------

@router.get("/{video_id}", response_model=VideoStatusResponse)
def get_video(video_id: str, db: Session = Depends(get_db)):
    row = _get_video_or_404(video_id, db)
    return VideoStatusResponse(
        id=row.id,
        filename=row.filename,
        duration=row.duration,
        resolution=row.resolution,
        status=row.status,
        created_at=row.created_at,
    )


# ---------------------------------------------------------------------------
# POST /videos/{id}/process  — kick off pipeline
# ---------------------------------------------------------------------------

@router.post("/{video_id}/process", response_model=JobResponse)
def process_video(
    video_id: str,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db),
):
    row = _get_video_or_404(video_id, db)

    if row.status not in (VideoStatus.uploaded, VideoStatus.error):
        raise HTTPException(409, f"Video is already in status '{row.status}'. Cannot reprocess.")

    # Lazy import to avoid loading heavy ML deps at startup
    from pipeline_runner import run_pipeline

    background_tasks.add_task(run_pipeline, video_id)

    return JobResponse(
        job_id=video_id,
        status="queued",
        message="Pipeline started. Poll GET /videos/{id} for progress.",
    )


# ---------------------------------------------------------------------------
# GET /videos/{id}/candidates  — ranked candidates with scores
# ---------------------------------------------------------------------------

@router.get("/{video_id}/candidates", response_model=CandidateListResponse)
def list_candidates(video_id: str, db: Session = Depends(get_db)):
    _get_video_or_404(video_id, db)

    candidates = (
        db.query(CandidateRow)
        .filter(CandidateRow.video_id == video_id)
        .all()
    )

    results: list[CandidateResponse] = []
    for c in candidates:
        score_row = (
            db.query(ScoreRow)
            .filter(ScoreRow.candidate_id == c.id)
            .first()
        )
        score = _score_row_to_schema(score_row) if score_row else None

        results.append(
            CandidateResponse(
                id=c.id,
                video_id=c.video_id,
                start_sec=c.start_sec,
                end_sec=c.end_sec,
                duration=round(c.end_sec - c.start_sec, 2),
                text=c.text,
                status=c.status,
                score=score,
            )
        )

    # Sort by final_score descending; unscored candidates go last
    results.sort(key=lambda r: r.score.final_score if r.score else -1, reverse=True)

    return CandidateListResponse(
        video_id=video_id,
        total=len(results),
        candidates=results,
    )


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _get_video_or_404(video_id: str, db: Session) -> VideoRow:
    row = db.query(VideoRow).filter(VideoRow.id == video_id).first()
    if not row:
        raise HTTPException(404, f"Video '{video_id}' not found.")
    return row


def _score_row_to_schema(row: ScoreRow) -> ScoreRecord:
    return ScoreRecord(
        id=row.id,
        candidate_id=row.candidate_id,
        hook=row.hook,
        context=row.context,
        payoff=row.payoff,
        standalone=row.standalone,
        value=row.value,
        virality=row.virality,
        final_score=row.final_score,
        reason=row.reason,
        missing_context=json_loads(row.missing_context_json),
        critic_verdict=row.critic_verdict,
        critic_reason=row.critic_reason,
        critic_confidence=row.critic_confidence,
    )
