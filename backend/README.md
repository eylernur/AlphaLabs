# AI Scientist — Backend

FastAPI backend for the AI Scientist pipeline. Handles hypothesis parsing, literature QC, experiment planning, scoring, and the self-improving feedback loop.

## Prerequisites

- Python 3.11+
- An [Anthropic API key](https://console.anthropic.com/) (Claude) **or** a [Google AI Studio key](https://aistudio.google.com/) (Gemini)
- A [Tavily API key](https://tavily.com/) for literature search

## Local Setup

```bash
# 1. Create and activate a virtual environment
cd backend
python -m venv venv
source venv/bin/activate        # Windows: venv\Scripts\activate

# 2. Install dependencies
pip install -r requirements.txt

# 3. Configure environment variables
cp ../.env.example .env
# Open .env and fill in your API keys (see configuration section below)

# 4. Start the server
uvicorn app.main:app --reload --port 8000
```

The API is now available at **http://localhost:8000**.  
Interactive docs: **http://localhost:8000/docs**

## Configuration (`.env`)

| Variable | Required | Description |
|---|---|---|
| `LLM_MODEL` | Yes | LiteLLM model string, e.g. `anthropic/claude-sonnet-4-5` or `gemini/gemini-2.5-flash` |
| `ANTHROPIC_API_KEY` | If using Claude | From [console.anthropic.com](https://console.anthropic.com/) |
| `GEMINI_API_KEY` | If using Gemini | From [aistudio.google.com](https://aistudio.google.com/) |
| `TAVILY_API_KEY` | Yes | From [tavily.com](https://tavily.com/) |
| `DATABASE_URL` | No | Defaults to `sqlite+aiosqlite:///./data/ai_scientist.db` |
| `SYNTHESIS_THRESHOLD` | No | Min corrections before domain rules are synthesised (default: `3`) |

### Switching the LLM model

Change a single line in `.env`:

```bash
# Claude (Anthropic)
LLM_MODEL=anthropic/claude-sonnet-4-5
ANTHROPIC_API_KEY=sk-ant-...

# Gemini (Google)
LLM_MODEL=gemini/gemini-2.5-flash
GEMINI_API_KEY=AIzaSy...
```

The backend uses [LiteLLM](https://github.com/BerriAI/litellm) under the hood, so any provider LiteLLM supports works here.

## Project Structure

```
backend/
├── app/
│   ├── agents/          # LLM agents (parser, QC, planner, scorer, critic …)
│   ├── models/          # SQLAlchemy ORM models
│   ├── orchestrator/    # Pipeline runner + SSE manager
│   ├── prompts/         # System & user prompt templates
│   ├── routers/         # FastAPI route handlers
│   ├── services/        # Feedback store, rule synthesis, memory retrieval
│   ├── config.py        # Pydantic settings (reads from .env)
│   ├── database.py      # Async SQLAlchemy engine + session factory
│   └── main.py          # FastAPI app entry point
├── data/                # SQLite database (git-ignored)
└── requirements.txt
```

## API Overview

| Method | Path | Description |
|---|---|---|
| `POST` | `/sessions` | Create a pipeline session with hypotheses |
| `POST` | `/pipeline/run` | Start the pipeline for a session |
| `GET` | `/pipeline/{session_id}/stream` | SSE stream of pipeline progress |
| `GET` | `/pipeline/{session_id}/results` | Final results after completion |
| `GET` | `/library` | All completed experiment plans |
| `POST` | `/plans/{plan_id}/correction` | Submit a scientist correction |
| `POST` | `/recommendations/from-library` | AI portfolio recommendation |

## Running with Docker

From the repo root:

```bash
docker compose up --build
```

The backend starts on port 8000 inside the container, exposed on the same port on the host.

## Database

SQLite is used by default for local development — no setup required, the file is created automatically at `data/ai_scientist.db`.

To reset to a clean state:

```bash
rm -f data/ai_scientist.db
uvicorn app.main:app --reload --port 8000   # recreates the schema on startup
```
