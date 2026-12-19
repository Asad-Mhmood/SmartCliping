"""
SQLAlchemy engine, session factory, and ORM table definitions.
All tables mirror the data model in the design document exactly.
"""

from __future__ import annotations

import json
from datetime import datetime, timezone

from sqlalchemy import (
    Column,
    Float,
    ForeignKey,
    Index,
    String,
    Text,
    create_engine,
    event,
)
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from config import settings


# ---------------------------------------------------------------------------
# Engine
# ---------------------------------------------------------------------------

engine = create_engine(
    settings.database_url,
    connect_args={"check_same_thread": False},  # SQLite only
    echo=False,
)

# Enable WAL mode for SQLite so reads don't block writes
@event.listens_for(engine, "connect")
def set_sqlite_pragma(dbapi_conn, _connection_record):
    cursor = dbapi_conn.cursor()
    cursor.execute("PRAGMA journal_mode=WAL")
    cursor.execute("PRAGMA foreign_keys=ON")
    cursor.close()


SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


def get_db():
    """FastAPI dependency — yields a DB session and closes it after the request."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


# ---------------------------------------------------------------------------
# ORM Base
# ---------------------------------------------------------------------------

class Base(DeclarativeBase):
    pass


# ---------------------------------------------------------------------------
# Tables
# ---------------------------------------------------------------------------

class VideoRow(Base):
    __tablename__ = "videos"

    id = Column(String, primary_key=True)
    filename = Column(String, nullable=False)
    duration = Column(Float, nullable=True)
    resolution = Column(String, nullable=True)
    status = Column(String, nullable=False, default="uploaded")
    audio_path = Column(String, nullable=True)
    created_at = Column(String, nullable=False)

    __table_args__ = (Index("ix_videos_status", "status"),)


class TranscriptRow(Base):
    __tablename__ = "transcripts"

    id = Column(String, primary_key=True)
    video_id = Column(String, ForeignKey("videos.id"), nullable=False)
    language = Column(String, nullable=False, default="en")
    segments_json = Column(Text, nullable=False)   # JSON array of TranscriptSegment
    created_at = Column(String, nullable=False)

    __table_args__ = (Index("ix_transcripts_video_id", "video_id"),)


class TopicRow(Base):
    __tablename__ = "topics"

    id = Column(String, primary_key=True)
    video_id = Column(String, ForeignKey("videos.id"), nullable=False)
    start_sec = Column(Float, nullable=False)
    end_sec = Column(Float, nullable=False)
    summary = Column(Text, nullable=False)
    text = Column(Text, nullable=False)

    __table_args__ = (Index("ix_topics_video_id", "video_id"),)


class CandidateRow(Base):
    __tablename__ = "candidates"

    id = Column(String, primary_key=True)
    video_id = Column(String, ForeignKey("videos.id"), nullable=False)
    start_sec = Column(Float, nullable=False)
    end_sec = Column(Float, nullable=False)
    text = Column(Text, nullable=False)
    topic_ids_json = Column(Text, nullable=False)  # JSON array of topic IDs
    status = Column(String, nullable=False, default="pending")

    __table_args__ = (
        Index("ix_candidates_video_id", "video_id"),
        Index("ix_candidates_status", "status"),
    )


class ScoreRow(Base):
    __tablename__ = "scores"

    id = Column(String, primary_key=True)
    candidate_id = Column(String, ForeignKey("candidates.id"), nullable=False)
    hook = Column(Float, nullable=False)
    context = Column(Float, nullable=False)
    payoff = Column(Float, nullable=False)
    standalone = Column(Float, nullable=False)
    value = Column(Float, nullable=False)
    virality = Column(Float, nullable=False)
    final_score = Column(Float, nullable=False)
    reason = Column(Text, nullable=False)
    missing_context_json = Column(Text, nullable=False, default="[]")
    critic_verdict = Column(String, nullable=True)
    critic_reason = Column(Text, nullable=True)
    critic_confidence = Column(Float, nullable=True)

    __table_args__ = (Index("ix_scores_candidate_id", "candidate_id"),)


class RenderRow(Base):
    __tablename__ = "renders"

    id = Column(String, primary_key=True)
    candidate_id = Column(String, ForeignKey("candidates.id"), nullable=False)
    file_path = Column(String, nullable=True)
    caption_style = Column(String, nullable=False, default="default")
    status = Column(String, nullable=False, default="pending")
    created_at = Column(String, nullable=False)

    __table_args__ = (Index("ix_renders_candidate_id", "candidate_id"),)


class EvaluationRow(Base):
    __tablename__ = "evaluations"

    id = Column(String, primary_key=True)
    candidate_id = Column(String, ForeignKey("candidates.id"), nullable=False)
    human_label = Column(String, nullable=False)
    notes = Column(Text, nullable=True)
    reviewer = Column(String, nullable=True)
    created_at = Column(String, nullable=False)

    __table_args__ = (Index("ix_evaluations_candidate_id", "candidate_id"),)


# ---------------------------------------------------------------------------
# Bootstrap
# ---------------------------------------------------------------------------

def create_tables():
    Base.metadata.create_all(bind=engine)


# ---------------------------------------------------------------------------
# Small helpers used by API routes
# ---------------------------------------------------------------------------

def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def json_loads(s: str) -> list:
    try:
        return json.loads(s)
    except Exception:
        return []
