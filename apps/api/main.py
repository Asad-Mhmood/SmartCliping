"""
FastAPI application entry point.
"""

from __future__ import annotations

import logging
import sys
from pathlib import Path

# ---------------------------------------------------------------------------
# Make shared packages importable before anything else
# ---------------------------------------------------------------------------
_root = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(_root / "packages" / "schemas"))
sys.path.insert(0, str(_root / "packages" / "agent"))
sys.path.insert(0, str(_root / "workers" / "pipeline"))
sys.path.insert(0, str(Path(__file__).resolve().parent))  # apps/api itself

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from config import settings
from database import create_tables
from routers import candidates, clips, evaluations, videos

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s  %(levelname)-8s  %(name)s — %(message)s",
)
logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# App
# ---------------------------------------------------------------------------

app = FastAPI(
    title="Clip Strategist API",
    description="Pipeline API for topic-aware short-form clip extraction.",
    version="1.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(videos.router)
app.include_router(candidates.router)
app.include_router(clips.router)
app.include_router(evaluations.router)


# ---------------------------------------------------------------------------
# Startup
# ---------------------------------------------------------------------------

@app.on_event("startup")
def on_startup():
    settings.uploads_dir.mkdir(parents=True, exist_ok=True)
    settings.renders_dir.mkdir(parents=True, exist_ok=True)
    create_tables()
    logger.info("Database ready. Uploads: %s  Renders: %s", settings.uploads_dir, settings.renders_dir)


@app.get("/health")
def health():
    return {"status": "ok"}
