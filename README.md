# AI Scientist

**From hypothesis to runnable experiment plan — powered by Claude & LiteLLM.**

An AI tool that takes a scientific hypothesis and generates a complete, operationally realistic experiment plan: protocol, materials with real catalog numbers, budget, timeline, and validation criteria. Built for Principal Investigators managing multiple hypotheses under budget constraints.

## Features

- **Single hypothesis mode** — enter one question, get a full plan
- **PI dashboard** — upload up to 10 hypotheses, score and rank them across novelty, evidence strength, cost, and risk
- **Literature QC** — automated novelty check against published work (protocols.io, Bio-protocol, PubMed) before planning
- **Budget & constraint optimization** — set experiment count and budget limits, get AI recommendations
- **Learning loop** — scientist corrections are synthesized into domain rules that improve future plans of the same type

## Quick Start (Docker)

```bash
# 1. Clone and configure
git clone https://github.com/YOUR_TEAM/ai-scientist.git
cd ai-scientist
cp .env.example .env
# Edit .env — set your LLM API key (ANTHROPIC_API_KEY or GEMINI_API_KEY) and TAVILY_API_KEY

# 2. Run
docker compose up --build

# 3. Open
# http://localhost
```

## Local Development

**Backend:**
```bash
cd backend
python -m venv venv && source venv/bin/activate
pip install -r requirements.txt
cp ../.env.example .env   # edit with your API keys (see backend/README.md)
# SQLite is the default for local dev — no PostgreSQL needed
uvicorn app.main:app --reload --port 8000
```

**Frontend:**
```bash
cd frontend
npm install
npm run dev
# Opens at http://localhost:5173, proxies /api → :8000
```

## Architecture

```
User Input (1–10 hypotheses)
         │
    Hypothesis Parser (LLM)            ← validates quality, scores 0–1
         │
   ┌─────┴──────────────────────────────┐
   │    per hypothesis, run in parallel  │
   │                                     │
   │  Literature QC (LLM)                │  ← Tavily search: protocols.io,
   │       │                             │    Bio-protocol, PubMed
   │  Experiment Planner (LLM)           │  ← Tavily: real protocols +
   │                                     │    supplier catalog numbers
   │                                     │    + domain rules from feedback
   └─────┬──────────────────────────────┘
         │
    Scorer + Ranker (LLM)               ← comparative 4-axis scoring
         │
    PI Dashboard                        ← budget filter, select N, recommend
         │
    Scientist Review ──► Feedback Store ──► Rule Synthesis (LLM)
         │                                           │
         └───────────────────────────────────────────┘
                         learning loop
```

## Tech Stack

| Layer | Technology |
|---|---|
| Frontend | React 18, Vite 5, Tailwind CSS 3, Zustand 5 |
| Backend | Python 3.11, FastAPI, SQLAlchemy 2.0 (async) |
| Database | PostgreSQL 16 (prod) / SQLite (dev) |
| AI | Claude (Anthropic) or Gemini (Google) via [LiteLLM](https://github.com/BerriAI/litellm) |
| Search | Tavily API (protocols.io, Bio-protocol, PubMed) |
| Streaming | Server-Sent Events (sse-starlette) |
| Deployment | Docker Compose, nginx |

## Demo Flow

1. **Single mode** — enter the HeLa + trehalose hypothesis → watch the literature check appear first (SSE `qc_done`), then the full plan renders (SSE `plan_done`) before scoring finishes
2. **PI mode** — paste 3 sample hypotheses → watch parallel progress bars → ranked scoring table → set a budget constraint → get AI recommendation
3. **Learning loop** — open plan review → correct a material concentration → submit → run a similar cell biology hypothesis → the new plan reflects the correction

## Sample Hypotheses

```
Replacing sucrose with trehalose as a cryoprotectant in the freezing medium will increase post-thaw viability of HeLa cells by at least 15 percentage points compared to the standard DMSO protocol.

Supplementing C57BL/6 mice with Lactobacillus rhamnosus GG for 4 weeks will reduce intestinal permeability by at least 30% compared to controls, measured by FITC-dextran assay.

A paper-based electrochemical biosensor functionalized with anti-CRP antibodies will detect C-reactive protein in whole blood at concentrations below 0.5 mg/L within 10 minutes.
```

## Cloud Deployment (no Docker)

**Backend → Railway / Render / Fly.io:**
1. Connect GitHub repo, set root directory to `backend/`
2. Set env vars: `LLM_MODEL`, `ANTHROPIC_API_KEY` (or `GEMINI_API_KEY`), `TAVILY_API_KEY`, `DATABASE_URL` (use platform's managed PostgreSQL)
3. Start command: `gunicorn app.main:app -w 2 -k uvicorn.workers.UvicornWorker -b 0.0.0.0:$PORT --timeout 300`

**Frontend → Vercel / Netlify:**
1. Connect GitHub repo, set root directory to `frontend/`
2. Build command: `npm run build`, output: `dist`
3. Set env var: `VITE_API_BASE=https://your-backend.railway.app/api`

**Database → Neon / Supabase / Railway PostgreSQL:**
- Connection string format: `postgresql+asyncpg://user:pass@host:5432/dbname`
- Set as `DATABASE_URL` on the backend service

## Team

Built for Hack-Nation × World Bank Youth Summit Global AI Hackathon 2026.

Challenge 04: The AI Scientist — powered by Fulcrum Science.
