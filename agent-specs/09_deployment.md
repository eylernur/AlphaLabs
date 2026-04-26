# 09 — Deployment + GitHub Repository

## Purpose
Ship a complete, cloneable GitHub repository that judges can run with one command. Covers Docker Compose for production, nginx reverse proxy, environment config, .gitignore, and README.

---

## Files to Create

```
ai-scientist/
├── docker-compose.yml
├── Dockerfile.backend
├── Dockerfile.frontend
├── nginx.conf
├── .env.example
├── .gitignore
└── README.md
```

---

## `docker-compose.yml`

```yaml
services:
  db:
    image: postgres:16-alpine
    environment:
      POSTGRES_USER: ai_scientist
      POSTGRES_PASSWORD: ${POSTGRES_PASSWORD:-devpassword}
      POSTGRES_DB: ai_scientist
    volumes:
      - pgdata:/var/lib/postgresql/data
    ports:
      - "5432:5432"
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U ai_scientist"]
      interval: 5s
      timeout: 3s
      retries: 5

  backend:
    build:
      context: .
      dockerfile: Dockerfile.backend
    environment:
      ANTHROPIC_API_KEY: ${ANTHROPIC_API_KEY}
      DATABASE_URL: postgresql+asyncpg://ai_scientist:${POSTGRES_PASSWORD:-devpassword}@db:5432/ai_scientist
      CORS_ORIGINS: '["http://localhost", "http://localhost:80"]'
      DEBUG: "false"
      SYNTHESIS_THRESHOLD: "3"
    depends_on:
      db:
        condition: service_healthy
    expose:
      - "8000"

  frontend:
    build:
      context: .
      dockerfile: Dockerfile.frontend
    ports:
      - "80:80"
    depends_on:
      - backend

volumes:
  pgdata:
```

---

## `Dockerfile.backend`

```dockerfile
FROM python:3.11-slim

WORKDIR /app

# System deps
RUN apt-get update && apt-get install -y --no-install-recommends gcc libpq-dev && \
    rm -rf /var/lib/apt/lists/*

# Python deps
COPY backend/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# App code
COPY backend/app ./app

# Run with gunicorn + uvicorn workers for production
CMD ["gunicorn", "app.main:app", \
     "-w", "2", \
     "-k", "uvicorn.workers.UvicornWorker", \
     "-b", "0.0.0.0:8000", \
     "--timeout", "300", \
     "--graceful-timeout", "60"]
```

Note: `--timeout 300` because experiment planning with web_search can take 30-60s per hypothesis. Default 30s would kill the worker mid-pipeline.

---

## `Dockerfile.frontend`

```dockerfile
FROM node:20-alpine AS build

WORKDIR /app

COPY frontend/package.json frontend/package-lock.json* ./
RUN npm ci

COPY frontend/ .
RUN npm run build

FROM nginx:alpine
COPY --from=build /app/dist /usr/share/nginx/html
COPY nginx.conf /etc/nginx/conf.d/default.conf

EXPOSE 80
```

---

## `nginx.conf`

```nginx
server {
    listen 80;
    server_name _;

    # Frontend (React SPA)
    location / {
        root /usr/share/nginx/html;
        index index.html;
        try_files $uri $uri/ /index.html;
    }

    # API proxy to backend
    location /api/ {
        proxy_pass http://backend:8000/api/;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;

        # SSE support — disable buffering
        proxy_buffering off;
        proxy_cache off;
        proxy_read_timeout 300s;

        # SSE chunked transfer
        proxy_set_header Connection '';
        proxy_http_version 1.1;
        chunked_transfer_encoding off;
    }
}
```

The `proxy_buffering off` and `Connection ''` directives are critical — without them nginx buffers SSE events and the frontend sees nothing until the buffer fills.

---

## `.env.example`

```env
# Required
ANTHROPIC_API_KEY=sk-ant-your-key-here

# Database (auto-configured in docker-compose, set manually for standalone)
DATABASE_URL=postgresql+asyncpg://ai_scientist:devpassword@localhost:5432/ai_scientist
POSTGRES_PASSWORD=devpassword

# Optional
CORS_ORIGINS=["http://localhost:5173"]
DEBUG=false
SYNTHESIS_THRESHOLD=3
```

---

## `.gitignore`

```gitignore
# Environment
.env
.env.production
.env.local

# Python
__pycache__/
*.py[cod]
*.egg-info/
venv/
.venv/

# Database
backend/data/
*.db

# Node
node_modules/
frontend/dist/

# IDE
.vscode/
.idea/
*.swp

# OS
.DS_Store
Thumbs.db

# Docker
pgdata/
```

---

## `README.md`

````markdown
# AI Scientist

**From hypothesis to runnable experiment plan — powered by Claude.**

An AI tool that takes a scientific hypothesis and generates a complete, operationally realistic experiment plan: protocol, materials with catalog numbers, budget, timeline, and validation criteria. Built for Principal Investigators managing multiple hypotheses under budget constraints.

## Features

- **Single hypothesis mode** — enter one question, get a full plan
- **PI dashboard** — upload up to 10 hypotheses, score and rank them across novelty, evidence strength, cost, and risk
- **Literature QC** — automated novelty check against published work before planning
- **Budget & constraint optimization** — set experiment count and budget limits, get AI recommendations
- **Learning loop** — scientist corrections are synthesized into domain rules that improve future plans

## Quick Start (Docker)

```bash
# 1. Clone and configure
git clone https://github.com/YOUR_TEAM/ai-scientist.git
cd ai-scientist
cp .env.example .env
# Edit .env and set ANTHROPIC_API_KEY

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
cp ../.env.example .env  # edit with your API key
# For local dev, SQLite is default — no PostgreSQL needed
uvicorn app.main:app --reload --port 8000
```

**Frontend:**
```bash
cd frontend
npm install
npm run dev
# Opens at http://localhost:5173, proxies /api to :8000
```

## Architecture

```
User Input (1–10 hypotheses)
         │
    Hypothesis Parser (Haiku)         ← validates quality
         │
   ┌─────┴─────┐
   │  per hypothesis, parallel  │
   │                            │
   │  Literature QC (Sonnet)    │     ← web_search for novelty
   │       │                    │
   │  Experiment Planner        │     ← web_search for protocols + catalog numbers
   │  (Sonnet)                  │       + domain rules from feedback loop
   └─────┬─────┘
         │
    Scorer + Ranker (Sonnet)          ← comparative 4-axis scoring
         │
    PI Dashboard                      ← budget filter, select N, recommend
         │
    Scientist Review ──► Feedback Store ──► Rule Synthesis (Haiku)
         │                                        │
         └────────────────────────────────────────┘
                    learning loop
```

## Tech Stack

| Layer | Technology |
|---|---|
| Frontend | React 18, Vite, Tailwind CSS 3, Zustand |
| Backend | Python 3.11, FastAPI, SQLAlchemy 2.0 (async) |
| Database | PostgreSQL 16 (prod) / SQLite (dev) |
| AI | Claude Sonnet 4.6 + Claude Haiku 4.5 via Anthropic API |
| Deployment | Docker Compose, nginx |

## Demo Flow for Judges

1. **Single mode**: Enter the cell biology sample hypothesis → watch QC result appear first → then full plan renders
2. **PI mode**: Paste 3 sample hypotheses → watch parallel processing → see ranked table → set budget constraint → get recommendation
3. **Learning loop**: Open plan review → correct a material concentration → submit → run a similar hypothesis → observe the correction reflected in the new plan

## Sample Hypotheses

```
Replacing sucrose with trehalose as a cryoprotectant in the freezing medium will increase post-thaw viability of HeLa cells by at least 15 percentage points compared to the standard DMSO protocol.

Supplementing C57BL/6 mice with Lactobacillus rhamnosus GG for 4 weeks will reduce intestinal permeability by at least 30% compared to controls, measured by FITC-dextran assay.

A paper-based electrochemical biosensor functionalized with anti-CRP antibodies will detect C-reactive protein in whole blood at concentrations below 0.5 mg/L within 10 minutes.
```

## Team

Built for Hack-Nation × World Bank Youth Summit Global AI Hackathon 2026.

Challenge 04: The AI Scientist — powered by Fulcrum Science.
````

---

## Alternative: Cloud Deployment (no Docker)

If Docker isn't available, deploy to managed platforms:

**Backend → Railway / Render / Fly.io:**
1. Connect GitHub repo, set root directory to `backend/`
2. Set env vars: `ANTHROPIC_API_KEY`, `DATABASE_URL` (use platform's managed PostgreSQL)
3. Start command: `gunicorn app.main:app -w 2 -k uvicorn.workers.UvicornWorker -b 0.0.0.0:$PORT --timeout 300`
4. Note the deployed URL (e.g. `https://ai-scientist-api.railway.app`)

**Frontend → Vercel / Netlify:**
1. Connect GitHub repo, set root directory to `frontend/`
2. Build command: `npm run build`, output: `dist`
3. Set env var: `VITE_API_BASE=https://ai-scientist-api.railway.app/api`
4. Add rewrite rule: `/api/*` → `https://ai-scientist-api.railway.app/api/:splat` (for SSE to work)

**Database → Neon / Supabase / Railway PostgreSQL:**
- Get connection string: `postgresql+asyncpg://user:pass@host:5432/dbname`
- Set as `DATABASE_URL` on the backend

---

## Do Not

- Do not commit `.env` to the repository — only `.env.example` with placeholder values.
- Do not use SQLite in Docker — always PostgreSQL via the `db` service.
- Do not set `proxy_buffering on` in nginx — it breaks SSE streaming completely.
- Do not set gunicorn timeout below 300s — experiment planning with web_search takes 30-60s.
- Do not skip the `healthcheck` on the PostgreSQL container — without it, the backend starts before the DB is ready and crashes on first request.
- Do not hardcode the Anthropic API key anywhere in source code — always read from environment.
