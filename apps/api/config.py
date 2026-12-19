"""
Central configuration loaded from environment variables / .env file.
All tuneable knobs live here — never scattered through the codebase.
"""

from __future__ import annotations

from pathlib import Path
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # -------------------------------------------------------------------
    # Paths
    # -------------------------------------------------------------------
    base_dir: Path = Path(__file__).resolve().parent.parent.parent
    data_dir: Path = Path(__file__).resolve().parent.parent.parent / "data"
    uploads_dir: Path = data_dir / "uploads"
    renders_dir: Path = data_dir / "renders"

    # -------------------------------------------------------------------
    # Database
    # -------------------------------------------------------------------
    database_url: str = "sqlite:///./clip_strategist.db"

    # -------------------------------------------------------------------
    # LLM
    # -------------------------------------------------------------------
    llm_model: str = "gpt-4o-mini"   # or gpt-4o, groq/llama-3.3-70b-versatile, gemini-1.5-flash
    llm_temperature: float = 0.1
    llm_max_tokens: int = 2048

    # API keys — set in .env, never committed
    openai_api_key: str = ""
    google_api_key: str = ""
    groq_api_key: str = ""
    openrouter_api_key: str = ""

    # -------------------------------------------------------------------
    # Pipeline tuning
    # -------------------------------------------------------------------
    whisper_model_size: str = "base"           # tiny | base | small | medium | large-v3
    whisper_device: str = "cpu"                # cpu | cuda
    whisper_compute_type: str = "int8"

    topic_window_tokens: int = 3000
    topic_window_overlap_tokens: int = 300

    candidate_min_sec: float = 20.0
    candidate_max_sec: float = 180.0
    candidate_target_sec: float = 60.0
    top_n_candidates: int = 5
    critic_top_k: int = 10                     # only run critic on top-k by scorer

    # -------------------------------------------------------------------
    # Feature flags
    # -------------------------------------------------------------------
    enable_youtube_publishing: bool = False
    enable_face_tracking: bool = True

    # -------------------------------------------------------------------
    # CORS (for Next.js dev server)
    # -------------------------------------------------------------------
    cors_origins: list[str] = ["http://localhost:3000"]


settings = Settings()
