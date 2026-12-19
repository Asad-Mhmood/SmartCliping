"""
/evaluations routes — submit and retrieve human labels for the eval harness.
"""

from __future__ import annotations

import uuid
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session

from database import CandidateRow, EvaluationRow, get_db, now_iso
from schemas import EvaluationRecord, HumanLabel

router = APIRouter(prefix="/evaluations", tags=["evaluations"])


class EvaluationRequest(BaseModel):
    candidate_id: str
    human_label: HumanLabel
    notes: Optional[str] = None
    reviewer: Optional[str] = None


# ---------------------------------------------------------------------------
# POST /evaluations
# ---------------------------------------------------------------------------

@router.post("", response_model=EvaluationRecord, status_code=201)
def submit_evaluation(body: EvaluationRequest, db: Session = Depends(get_db)):
    # Verify the candidate exists
    if not db.query(CandidateRow).filter(CandidateRow.id == body.candidate_id).first():
        raise HTTPException(404, f"Candidate '{body.candidate_id}' not found.")

    row = EvaluationRow(
        id=uuid.uuid4().hex,
        candidate_id=body.candidate_id,
        human_label=body.human_label,
        notes=body.notes,
        reviewer=body.reviewer,
        created_at=now_iso(),
    )
    db.add(row)
    db.commit()
    db.refresh(row)

    return EvaluationRecord(
        id=row.id,
        candidate_id=row.candidate_id,
        human_label=row.human_label,
        notes=row.notes,
        reviewer=row.reviewer,
        created_at=row.created_at,
    )


# ---------------------------------------------------------------------------
# GET /evaluations?video_id=...
# ---------------------------------------------------------------------------

@router.get("", response_model=List[EvaluationRecord])
def list_evaluations(video_id: Optional[str] = None, db: Session = Depends(get_db)):
    query = db.query(EvaluationRow)

    if video_id:
        # Join through candidates to filter by video
        candidate_ids = [
            c.id
            for c in db.query(CandidateRow).filter(CandidateRow.video_id == video_id).all()
        ]
        query = query.filter(EvaluationRow.candidate_id.in_(candidate_ids))

    rows = query.all()
    return [
        EvaluationRecord(
            id=r.id,
            candidate_id=r.candidate_id,
            human_label=r.human_label,
            notes=r.notes,
            reviewer=r.reviewer,
            created_at=r.created_at,
        )
        for r in rows
    ]
