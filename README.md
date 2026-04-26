# 🔬 AI Scientist

## 📑 Table of Contents

- [The Problem](#-the-problem)
- [Target Audience](#-target-audience)
- [Solution Overview](#-solution-overview)
- [Core Features](#-core-features)
- [Unique Selling Proposition](#-unique-selling-proposition)
- [Architecture & Tech Stack](#-architecture--tech-stack)
- [System Workflow](#-system-workflow)
- [Results & Impact](#-results--impact)
- [Getting Started](#-getting-started)
- [Future Improvements](#-future-improvements)

## 🚩 The Problem

Principal Investigators and research scientists face a time-consuming, error-prone experiment design process:

- Manually reviewing prior literature to assess novelty before committing to a hypothesis
- Writing protocols from scratch despite similar experiments having been done before
- Estimating realistic budgets and timelines without structured tooling
- Repeating the same planning mistakes across experiments
- Managing multiple competing hypotheses with limited funding

Experiment planning is slow, inconsistent, and fails to capture institutional knowledge from past corrections.

## 🎯 Target Audience

AI Scientist is designed for:
- Principal Investigators managing research portfolios
- Research scientists and postdocs drafting experiment plans
- PhD students preparing their first experimental designs
- Lab managers coordinating multi-hypothesis projects
- Research teams participating in grant-driven timelines

Anyone who needs to go from a scientific idea to a fundable, reproducible experiment plan — fast and reliably.

## 💡 Solution Overview

AI Scientist replaces manual experiment planning with an agent-driven scientific pipeline.

Users express a scientific hypothesis in plain language:

```
"A paper-based electrochemical biosensor functionalized with anti-CRP antibodies
will detect C-reactive protein in whole blood at concentrations below 0.5 mg/L
within 10 minutes, matching laboratory ELISA sensitivity without requiring
sample preprocessing."
```

AI Scientist then:

1. Parses and validates the hypothesis structure
2. Runs automated literature QC against published protocols and prior art
3. Generates a complete experiment plan: protocol steps, materials with catalog numbers, budget, timeline, and validation criteria
4. Scores and ranks competing hypotheses across four axes
5. Learns from scientist corrections and applies that knowledge to future plans

All through a real-time streaming interface with progressive plan rendering.

## ✨ Core Features

### 🧪 Single Hypothesis Mode
- Enter one hypothesis, receive a fully structured experiment plan
- Real-time streaming updates as each pipeline stage completes
- Literature novelty badge and references shown before the plan arrives

### 📋 PI Dashboard — Batch Mode
- Submit up to 10 hypotheses simultaneously
- Parallel pipeline execution with individual progress tracking
- Comparative scoring table across novelty, evidence, cost, and risk
- Budget constraint filter and AI portfolio recommendation

### 📚 Automated Literature QC
- Searches protocols.io, Bio-protocol, Nature Protocols, JoVE, OpenWetWare, and PubMed in parallel
- Assesses novelty signal: breakthrough / incremental / replication / zero novelty
- Surfaces cited gaps and evidence strength before any planning begins

### 🗂 Experiment Planning Engine
- Step-by-step protocol with durations and responsible roles
- Materials list with real supplier catalog numbers (Sigma-Aldrich, Thermo Fisher, ATCC)
- Itemised budget anchored to real-world reagent prices
- Phased timeline with milestones and dependencies
- Validation criteria, statistical approach, and failure modes

### 🤖 Self-Improving Learning Loop
- Scientists correct any part of the plan after review
- Corrections are stored with full context (what changed, why, in which experiment)
- A synthesis agent distils corrections into domain rules (e.g. "for biosensor experiments, always include a BSA blocking step")
- Future plans of the same type automatically incorporate those rules

### 🧠 Memory Critic Agent
- Reviews the generated plan against all stored memories before delivery
- Catches repeated mistakes proactively — before the scientist sees the plan

### 📡 Real-Time Streaming UI
- Server-Sent Events stream each pipeline stage as it completes
- Plan sections render progressively — no waiting for the full response
- "Improved from past experiments" card explains exactly what learning was applied and why

## 🚀 Unique Selling Proposition

AI Scientist is not a text generator — it is a self-improving scientific planning system.

✅ End-to-end pipeline: hypothesis → literature QC → protocol → budget → scoring

✅ Learns from every scientist correction — plans get better over time

✅ Real literature grounding via live web search before any planning

✅ Realistic, anchored budget estimates (not hallucinated costs)

✅ Parallel batch processing for PI-level portfolio decisions

✅ Provider-agnostic LLM: swap Claude, Gemini, or any LiteLLM-supported model in one line

✅ Streaming UI with progressive rendering — no blank waiting screens

## 🏗 Architecture & Tech Stack

### Backend
- FastAPI (Python 3.11)
- SQLAlchemy 2.0 async with SQLite (dev) / PostgreSQL (prod)
- Server-Sent Events via sse-starlette for real-time streaming
- Pydantic v2 for settings and validation

### AI Agents
- Multi-agent pipeline architecture
- Provider-agnostic via [LiteLLM](https://github.com/BerriAI/litellm) (Claude, Gemini, OpenAI, or any supported model)
  - Hypothesis Parser Agent
  - Literature QC Agent
  - Experiment Planner Agent (two-call split: protocol + budget)
  - Scorer & Ranker Agent
  - Domain Rule Synthesis Agent
  - Memory Critic Agent
  - Correction Apply Agent
  - Recommendation Agent

### Literature Search
- Tavily Search API for real-time web retrieval
- 8 parallel queries per QC pass across protocol repositories and PubMed
- Automatic deduplication and context formatting for LLM consumption

### Learning & Memory
- Cosine similarity retrieval over stored feedback (in-database)
- Similarity threshold filtering to suppress low-relevance memories
- Rule synthesis triggered after configurable correction threshold

### Frontend
- React 18 + Vite 5
- Tailwind CSS 3 for styling
- Zustand for global state management
- React Router v6
- SSE consumption for live pipeline updates

## 🔄 System Workflow

1. User submits one hypothesis (Single Mode) or up to 10 (PI Dashboard)
2. **Parser Agent** validates hypothesis structure and extracts intervention, outcome, mechanism, and domain
3. **Literature QC Agent** fires 8 parallel Tavily searches; LLM assesses novelty and evidence strength
4. **Experiment Planner Agent** searches for real protocols and supplier data, then generates protocol + materials, followed by budget + timeline + validation
5. **Memory Critic Agent** reviews the plan against stored corrections and domain rules — fixes mistakes before delivery
6. **Scorer Agent** ranks all plans comparatively across novelty, evidence, cost, and risk
7. Scientist reviews the plan, optionally corrects any section
8. Corrections are stored with full context; **Rule Synthesis Agent** distils patterns into domain rules
9. Next experiment of the same type inherits the accumulated knowledge

## 📈 Results & Impact

AI Scientist successfully demonstrates:

- Fully working end-to-end agentic experiment planning pipeline
- Real-time streaming UI with progressive plan rendering
- Live literature grounding via parallel web search before planning
- Self-improving learning loop that applies past corrections to future plans
- Parallel batch processing with comparative scoring for PI-level decisions
- Proactive mistake prevention via Memory Critic before plan delivery
- Provider-agnostic LLM integration — switch models in one environment variable

### Outcome

AI Scientist significantly reduces:
- Time from hypothesis to actionable experiment plan
- Repeated planning mistakes across similar experiments
- Budget estimation errors through real-world price anchoring
- Literature review overhead before committing to a direction

While improving:
- Protocol reproducibility and completeness
- Institutional knowledge capture and reuse
- Funding decision quality through transparent comparative scoring
- Scientist trust through explainable "what learning was applied" summaries

## 🚀 Getting Started

**Prerequisites:** Python 3.11+, Node.js 18+, an Anthropic or Gemini API key, a Tavily API key.

**Backend:**
```bash
cd backend
python -m venv venv && source venv/bin/activate
pip install -r requirements.txt
cp ../.env.example .env   # add your API keys
uvicorn app.main:app --reload --port 8000
```

**Frontend:**
```bash
cd frontend
npm install
npm run dev
# Opens at http://localhost:5173
```

See [`backend/README.md`](backend/README.md) for full configuration options, model switching, and deployment instructions.

## 🔮 Future Improvements

- Faster pipeline via model tiering (fast model for parse/QC, powerful model for planning only)
- Live supplier API integrations for real-time pricing and availability
- Export to PDF / Word for grant submission
- Collaborative review mode for multi-PI teams
- Integration with electronic lab notebooks (ELN)
- Advanced semantic memory retrieval with vector database
- Fine-tuned domain-specific models for specialised experiment types

---

Built for **Hack-Nation × World Bank Youth Summit Global AI Hackathon 2026** — Challenge 04: The AI Scientist, powered by Fulcrum Science.
