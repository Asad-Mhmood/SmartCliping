"""
Request/response shapes for the FastAPI layer and LLM structured outputs.
"""

from __future__ import annotations

from typing import List, Optional
from pydantic import BaseModel, Field

from .models import (
    VideoStatus,
    CandidateStatus,
    RenderStatus,
    CriticVerdict,
    ScoreRecord,
)


# ---------------------------------------------------------------------------
# API responses
# ---------------------------------------------------------------------------

class VideoUploadResponse(BaseModel):
    id: str
    filename: str
    status: VideoStatus


class VideoStatusResponse(BaseModel):
    id: str
    filename: str
    duration: Optional[float] = None
    resolution: Optional[str] = None
    status: VideoStatus
    created_at: str


class CandidateResponse(BaseModel):
    id: str
    video_id: str
    start_sec: float
    end_sec: float
    duration: float
    text: str
    status: CandidateStatus
    score: Optional[ScoreRecord] = None


class CandidateListResponse(BaseModel):
    video_id: str
    total: int
    candidates: List[CandidateResponse]


# ---------------------------------------------------------------------------
# API requests
# ---------------------------------------------------------------------------

class ApproveRequest(BaseModel):
    approved: bool
    notes: Optional[str] = None


class RenderRequest(BaseModel):
    caption_style: str = "default"


class JobResponse(BaseModel):
    job_id: str
    status: str
    message: str


# ---------------------------------------------------------------------------
# LLM structured outputs (Scorer and Critic contracts from the design doc)
# ---------------------------------------------------------------------------

class ScorerOutput(BaseModel):
    """Exact contract the scorer LLM must return."""
    candidate_id: str
    hook_score: float = Field(ge=0, le=10)
    context_score: float = Field(ge=0, le=10)
    payoff_score: float = Field(ge=0, le=10)
    standalone_score: float = Field(ge=0, le=10)
    value_score: float = Field(ge=0, le=10)
    virality_score: float = Field(ge=0, le=10)
    reason: str
    missing_context: List[str] = []

    @property
    def final_score(self) -> float:
        return (
            0.30 * self.standalone_score
            + 0.25 * self.hook_score
            + 0.20 * self.payoff_score
            + 0.15 * self.context_score
            + 0.10 * self.value_score
        )


class CriticOutput(BaseModel):
    """Exact contract the critic LLM must return."""
    candidate_id: str
    verdict: CriticVerdict
    confidence: float = Field(ge=0.0, le=1.0)
    reason: str
    suggested_fix: Optional[str] = None
