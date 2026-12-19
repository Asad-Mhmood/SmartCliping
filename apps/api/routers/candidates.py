"""
/candidates routes — approve/reject and render trigger.
"""

from __future__ import annotations

import uuid

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException
from sqlalchemy.orm import Session

from database import CandidateRow, RenderRow, get_db, now_iso
from schemas import (
    ApproveRequest,
    CandidateStatus,
    JobResponse,
    RenderRequest,
    RenderStatus,
)

router = APIRouter(prefix="/candidates", tags=["candidates"])


# ---------------------------------------------------------------------------
# POST /candidates/{id}/approve
# ---------------------------------------------------------------------------

@router.post("/{candidate_id}/approve", response_model=JobResponse)
def approve_candidate(
    candidate_id: str,
    body: ApproveRequest,
    db: Session = Depends(get_db),
):
    row = _get_candidate_or_404(candidate_id, db)
    row.status = CandidateStatus.approved if body.approved else CandidateStatus.rejected
    db.commit()

    return JobResponse(
        job_id=candidate_id,
        status=row.status,
        message=f"Candidate marked as '{row.status}'.",
    )


# ---------------------------------------------------------------------------
# POST /candidates/{id}/render
# ---------------------------------------------------------------------------

@router.post("/{candidate_id}/render", response_model=JobResponse)
def render_candidate(
    candidate_id: str,
    body: RenderRequest,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db),
):
    candidate = _get_candidate_or_404(candidate_id, db)

    if candidate.status != CandidateStatus.approved:
        raise HTTPException(
            409,
            "Only approved candidates can be rendered. "
            f"Current status: '{candidate.status}'.",
        )

    render_id = uuid.uuid4().hex
    render_row = RenderRow(
        id=render_id,
        candidate_id=candidate_id,
        caption_style=body.caption_style,
        status=RenderStatus.pending,
        created_at=now_iso(),
    )
    db.add(render_row)
    db.commit()

    from render_runner import run_render

    background_tasks.add_task(run_render, render_id)

    return JobResponse(
        job_id=render_id,
        status="queued",
        message="Render started. Poll GET /clips/{render_id} for progress.",
    )


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _get_candidate_or_404(candidate_id: str, db: Session) -> CandidateRow:
    row = db.query(CandidateRow).filter(CandidateRow.id == candidate_id).first()
    if not row:
        raise HTTPException(404, f"Candidate '{candidate_id}' not found.")
    return row
