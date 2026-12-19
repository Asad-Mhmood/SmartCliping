"""
Core data models. These mirror the database tables exactly.
Every field that maps to a DB column is typed here.
"""

from __future__ import annotations

import enum
from typing import List, Optional
from pydantic import BaseModel, Field


# ---------------------------------------------------------------------------
# Enumerations
# ---------------------------------------------------------------------------

class VideoStatus(str, enum.Enum):
    uploaded = "uploaded"
    extracting = "extracting"
    transcribing = "transcribing"
    segmenting = "segmenting"
    scoring = "scoring"
    done = "done"
    error = "error"


class CandidateStatus(str, enum.Enum):
    pending = "pending"
    approved = "approved"
    rejected = "rejected"


class RenderStatus(str, enum.Enum):
    pending = "pending"
    rendering = "rendering"
    done = "done"
    error = "error"


class HumanLabel(str, enum.Enum):
    standalone = "standalone"
    context_dependent = "context_dependent"
    weak = "weak"


class CriticVerdict(str, enum.Enum):
    accept = "accept"
    revise = "revise"
    reject = "reject"


# ---------------------------------------------------------------------------
# Domain models
# ---------------------------------------------------------------------------

class VideoRecord(BaseModel):
    id: str
    filename: str
    duration: float          # seconds
    resolution: str          # e.g. "1920x1080"
    status: VideoStatus
    audio_path: Optional[str] = None
    created_at: str          # ISO8601


class TranscriptSegment(BaseModel):
    start: float
    end: float
    text: str
    confidence: float


class TranscriptRecord(BaseModel):
    id: str
    video_id: str
    language: str
    segments: List[TranscriptSegment]
    created_at: str


class TopicBlock(BaseModel):
    id: str
    video_id: str
    start_sec: float
    end_sec: float
    summary: str
    text: str


class CandidateRecord(BaseModel):
    id: str
    video_id: str
    start_sec: float
    end_sec: float
    text: str
    topic_ids: List[str]
    status: CandidateStatus = CandidateStatus.pending


class ScoreRecord(BaseModel):
    id: str
    candidate_id: str
    hook: float = Field(ge=0, le=10)
    context: float = Field(ge=0, le=10)
    payoff: float = Field(ge=0, le=10)
    standalone: float = Field(ge=0, le=10)
    value: float = Field(ge=0, le=10)
    virality: float = Field(ge=0, le=10)
    final_score: float
    reason: str
    missing_context: List[str] = []
    critic_verdict: Optional[CriticVerdict] = None
    critic_reason: Optional[str] = None
    critic_confidence: Optional[float] = None


class RenderRecord(BaseModel):
    id: str
    candidate_id: str
    file_path: Optional[str] = None
    caption_style: str = "default"
    status: RenderStatus = RenderStatus.pending
    created_at: str


class EvaluationRecord(BaseModel):
    id: str
    candidate_id: str
    human_label: HumanLabel
    notes: Optional[str] = None
    reviewer: Optional[str] = None
    created_at: str
