# Installation Guide

## Prerequisites

### Required
- **Python 3.11+** — [Download](https://www.python.org/downloads/)
- **Node.js 20+** — [Download](https://nodejs.org/)
- **FFmpeg** — Must be on PATH
  - Windows: Download from [ffmpeg.org](https://ffmpeg.org/download.html) or install via `winget install FFmpeg`
  - Verify with: `ffmpeg -version`

### For LLM access (pick one)
- **Google AI Studio API key** (recommended, free) — [Get key](https://aistudio.google.com/app/apikey)
- Groq API key (alternative free tier) — [Get key](https://console.groq.com/)
- OpenRouter API key — [Get key](https://openrouter.ai/)

---

## Windows Installation (Recommended Path)

### Step 1: Install core dependencies

```powershell
cd apps\api
python -m venv .venv
.venv\Scripts\activate
pip install --upgrade pip
pip install -r requirements.txt
```

**If you encounter Rust compilation errors:**

The issue is likely with `sentence-transformers` or `tokenizers`. These are **optional** for the MVP. Comment them out in `requirements.txt`:

```txt
# sentence-transformers>=3.0.0  # optional - only for advanced similarity
# chromadb>=0.5.0               # optional
```

Then retry: `pip install -r requirements.txt`

### Step 2: Configure environment

```powershell
cd ..\..
cp .env.example .env
```

Edit `.env` and set your API key:

```env
GOOGLE_API_KEY=your_actual_key_here
LLM_MODEL=gemini/gemini-1.5-flash
```

### Step 3: Start the API

```powershell
cd apps\api
.venv\Scripts\activate
uvicorn main:app --reload --port 8000
```

The API is now at **http://localhost:8000**. Visit http://localhost:8000/docs to verify.

### Step 4: Start the frontend (new terminal)

```powershell
cd apps\web
npm install
npm run dev
```

Frontend is now at **http://localhost:3000**.

---

## Troubleshooting

### "FFmpeg not found"
- Install FFmpeg: `winget install FFmpeg`
- Or download from https://ffmpeg.org/download.html and add to PATH
- Verify: `ffmpeg -version`

### "Rust toolchain required"
This means a dependency needs compilation. Options:
1. **Skip optional deps** — comment out `sentence-transformers` and `chromadb` in requirements.txt
2. **Install Rust** — https://rustup.rs/ (10 min download + install)
3. **Use pre-built wheels** — upgrade pip: `pip install --upgrade pip`

### "Module not found" errors
Make sure you're in the venv:
```powershell
cd apps\api
.venv\Scripts\activate
```

### "Port already in use"
Kill the process or change the port:
```powershell
uvicorn main:app --reload --port 8001
```

### LLM quota exceeded
- Google AI Studio free tier: 15 requests/min
- Switch to Groq by editing `.env`:
  ```env
  LLM_MODEL=groq/llama3-8b-8192
  GROQ_API_KEY=your_groq_key
  ```

---

## Docker Installation (Alternative)

**Prerequisites:** Docker Desktop installed

```powershell
cp .env.example .env
# Edit .env and set GOOGLE_API_KEY

docker-compose up --build
```

API: http://localhost:8000  
UI:  http://localhost:3000

**Note:** First build takes ~10 minutes due to ML dependencies.

---

## Minimal Test Run

Once both servers are running:

1. Open **http://localhost:3000**
2. Drag a short video (2-5 minutes is fine for testing)
3. Click "Upload and Process"
4. Watch the pipeline progress
5. When done, review the candidates and approve one
6. Click "Render Clip" and download the result

---

## Production Deployment

For deployment to a VPS or cloud instance:

1. Use the Docker setup
2. Set environment variables in `.env` (never commit it)
3. Mount `/data` volume for uploads, renders, and DB persistence
4. Add nginx reverse proxy for HTTPS
5. Consider upgrading to Postgres (change `DATABASE_URL` in `.env`)

See the [Design Document](docs/design.md) for scaling notes.
