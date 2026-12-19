# Clip Strategist Agent

A local-first AI pipeline that converts a long-form video into ranked short-form clip candidates. Unlike generic clipping tools, it optimises for **standalone topic completeness** — every selected clip must have a clear hook, enough context, and a payoff so a new viewer can understand it without watching the full video.

---

## Architecture

```
Next.js Review UI (port 3000)
        │
        ▼
FastAPI API (port 8000) ──► SQLite (clip_strategist.db)
        │
        ▼
Background Worker
   ├── FFmpeg:          audio extraction (Stage 2)
   ├── faster-whisper:  transcription with word-level timestamps (Stage 3)
   ├── LangGraph/LLM:   topic segmentation (Stage 4)
   ├── Python:          candidate generation (Stage 5)
   ├── LangGraph/LLM:   scorer agent (Stage 6)
   ├── LangGraph/LLM:   critic agent (Stage 6)
   ├── Python:          ranker with diversity penalty (Stage 7)
   └── FFmpeg:          9:16 crop, captions, render (Stage 9)
```

The pipeline runs as FastAPI background tasks (no separate queue needed for MVP).

---

## Repository Layout

```
clip-strategist/
  apps/
    web/                 Next.js 14 frontend (TypeScript + Tailwind)
    api/                 FastAPI backend
      main.py            app entry point
      config.py          all settings loaded from .env
      database.py        SQLAlchemy ORM + SQLite
      pipeline_runner.py orchestrates pipeline stages
      render_runner.py   orchestrates rendering
      routers/
        videos.py        POST /videos, GET /videos/{id}, POST /videos/{id}/process
        candidates.py    POST /candidates/{id}/approve, POST /candidates/{id}/render
        clips.py         GET /clips/{id}, GET /clips/{id}/download
        evaluations.py   POST /evaluations, GET /evaluations
  workers/
    pipeline/
      audio_extractor.py  Stage 2: FFmpeg WAV extraction
      transcriber.py      Stage 3: faster-whisper
      topic_segmenter.py  Stage 4: LLM topic boundaries
      candidate_generator.py Stage 5: build clip candidates
      scorer.py           Stage 6: LLM scorer + critic
      ranker.py           Stage 7: diversity-aware ranking
      renderer.py         Stage 9: FFmpeg 9:16 render + captions
  packages/
    agent/
      llm_client.py       LiteLLM wrapper — logs every call to data/llm_logs/
      nodes/
        planner.py        Planner node
        scorer.py         Scorer node
        critic.py         Critic node
        ranker.py         Ranker node (pure Python, no LLM)
      prompts/
        planner.txt       Versioned planner prompt
        scorer.txt        Versioned scorer prompt
        critic.txt        Versioned critic prompt
    schemas/
      models.py           Core Pydantic data models (mirror DB tables)
      api.py              API request/response shapes + LLM output contracts
    eval/
      metrics.py          standalone_approval_rate, top5_precision, etc.
      run_eval.py         CLI evaluation script
  data/
    uploads/              uploaded video files
    renders/              rendered 9:16 clips
    gold_set/             gold_set.csv for evaluation
    llm_logs/             every LLM call logged as JSON
  docs/
    design.md             original technical design document
  docker-compose.yml
  .env.example
```

---

## Quick Start (local, no Docker)

### Prerequisites

- Python 3.11+
- Node.js 20+
- FFmpeg installed and on PATH (`ffmpeg -version` should work)
- A free LLM API key — Google AI Studio is recommended (free, no card)

### 1. Clone and configure

```bash
cd clip-strategist
cp .env.example .env
# Edit .env — set at minimum GOOGLE_API_KEY and LLM_MODEL
```

### 2. Install Python dependencies

```bash
cd apps/api
pip install -r requirements.txt
```

### 3. Start the API

```bash
# From apps/api/
uvicorn main:app --reload --port 8000
```

The API is now available at http://localhost:8000. Visit http://localhost:8000/docs for the interactive Swagger UI.

### 4. Install and start the frontend

```bash
cd apps/web
npm install
npm run dev
```

Open http://localhost:3000.

---

## Quick Start (Docker)

```bash
cp .env.example .env
# Edit .env

docker-compose up --build
```

API: http://localhost:8000  
UI:  http://localhost:3000

---

## End-to-End Workflow

1. **Upload** — drag a 30-40 minute MP4 or MOV onto the upload screen.
2. **Process** — click "Upload and Process". The pipeline starts automatically.
3. **Watch progress** — the status screen polls every 4 seconds and shows the active stage.
4. **Review** — once processing is done, the review screen shows ranked candidate cards with:
   - transcript excerpt
   - scores (standalone, hook, payoff, context, value)
   - critic verdict (accept / revise / reject)
   - missing context warnings
5. **Approve or reject** each candidate.
6. **Render** approved clips — click "Render Clip" on any approved card.
7. **Download** — the clip detail page shows render progress and a download button.
8. **Evaluate** — go to `/evaluation`, paste candidate IDs, and label them for the gold set.

---

## Scoring Formula

```
final_score = 0.30 × standalone
            + 0.25 × hook
            + 0.20 × payoff
            + 0.15 × context
            + 0.10 × value
```

Virality is stored but not used in primary ranking. It acts as a tie-breaker.

---

## LLM Configuration

Swap the model by editing `.env`:

```env
# Google AI Studio (default)
LLM_MODEL=gemini/gemini-1.5-flash
GOOGLE_API_KEY=...

# Groq (alternative)
LLM_MODEL=groq/llama3-8b-8192
GROQ_API_KEY=...

# OpenRouter
LLM_MODEL=openrouter/mistralai/mistral-7b-instruct
OPENROUTER_API_KEY=...
```

LiteLLM handles the provider differences. All calls are logged to `data/llm_logs/` for debugging.

---

## Running the Evaluation

After labelling clips via the UI:

```bash
# Metrics for a single video
python packages/eval/run_eval.py --video_id <id>

# All videos
python packages/eval/run_eval.py --all

# Compare agent vs fixed-window baseline
python packages/eval/run_eval.py --all --baseline
```

Output is printed as a Markdown table and saved to `eval_report.json`.

---

## Evaluation Metrics

| Metric | Description |
|---|---|
| `standalone_approval_rate` | % of selected clips labelled "standalone" by a human |
| `top5_precision` | % of top-5 clips that are usable |
| `context_dependency_rate` | % of selected clips that require missing context |
| `duplicate_topic_rate` | % of selected clips covering the same topic |

---

## Configuration Reference

All settings are in `apps/api/config.py` and loaded from `.env`.

| Variable | Default | Description |
|---|---|---|
| `LLM_MODEL` | `gemini/gemini-1.5-flash` | LiteLLM model string |
| `WHISPER_MODEL_SIZE` | `base` | tiny / base / small / medium / large-v3 |
| `WHISPER_DEVICE` | `cpu` | cpu or cuda |
| `TOP_N_CANDIDATES` | `5` | Maximum candidates returned |
| `CRITIC_TOP_K` | `10` | How many candidates the critic reviews |
| `CANDIDATE_MIN_SEC` | `20` | Minimum clip duration |
| `CANDIDATE_MAX_SEC` | `180` | Maximum clip duration |
| `ENABLE_YOUTUBE_PUBLISHING` | `false` | Feature-flagged YouTube upload |
| `ENABLE_FACE_TRACKING` | `true` | MediaPipe face crop; falls back to centre |

---

## API Reference

| Method | Endpoint | Description |
|---|---|---|
| POST | `/videos` | Upload a video file |
| GET | `/videos/{id}` | Get metadata and pipeline status |
| POST | `/videos/{id}/process` | Start the pipeline |
| GET | `/videos/{id}/candidates` | Get ranked candidates with scores |
| POST | `/candidates/{id}/approve` | Approve or reject a candidate |
| POST | `/candidates/{id}/render` | Render an approved candidate |
| GET | `/clips/{id}` | Get render status |
| GET | `/clips/{id}/download` | Download a rendered clip |
| POST | `/clips/{id}/publish/youtube` | Upload to YouTube (feature-flagged) |
| POST | `/evaluations` | Submit a human label |
| GET | `/evaluations` | List evaluations |

---

## Rendering Specification

- **Output:** MP4, H.264, AAC
- **Resolution:** 1080×1920 (9:16)
- **FPS:** source FPS capped at 30
- **Captions:** word-level ASS subtitles, safe margins
- **Crop:** face-centred via MediaPipe; falls back to centre crop
- **Audio:** loudness normalised to −14 LUFS
- **File naming:** `{video_id}_{candidate_id}_{render_id}.mp4`

---

## Limitations (v1)

- Single-threaded pipeline — one video at a time per process.
- No real-time face tracking; uses sampled frames at 4 points in the clip.
- LLM topic boundaries depend on model quality; small models may produce coarse topics.
- YouTube publishing requires manual OAuth setup.

---

## Four-Week Roadmap

| Week | Focus |
|---|---|
| 1 | Audio extraction, transcription, topic segmentation |
| 2 | Candidate generation, scorer, critic, gold set |
| 3 | Rendering, captions, face tracking |
| 4 | UI, approval workflow, evaluation report, demo |
