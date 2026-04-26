# Project Structure — AI Scientist

---

## Stack

| Layer | Dev | Production |
|---|---|---|
| Frontend | React 18 + Vite 5 + Tailwind 3 | nginx serving static build |
| Backend | FastAPI + uvicorn (reload) | Gunicorn + uvicorn workers |
| Database | SQLite via aiosqlite | PostgreSQL 16 via asyncpg |
| AI | Anthropic SDK (async) | Same |
| Streaming | SSE via sse-starlette | Same |
| Deployment | localhost | Docker Compose or Railway/Fly.io |

---

## Full Folder Structure

```
ai-scientist/
│
├── docker-compose.yml              # PostgreSQL + backend + frontend
├── Dockerfile.backend
├── Dockerfile.frontend
├── nginx.conf                       # Reverse proxy: /api → backend
├── .env.production.example
│
├── backend/
│   ├── app/
│   │   ├── main.py
│   │   ├── config.py
│   │   ├── database.py
│   │   │
│   │   ├── models/
│   │   │   ├── __init__.py
│   │   │   ├── session.py
│   │   │   ├── hypothesis.py        # + hypothesis_quality, quality_issues
│   │   │   ├── qc_result.py
│   │   │   ├── experiment_plan.py
│   │   │   ├── score.py
│   │   │   ├── feedback.py
│   │   │   └── domain_rule.py       # NEW — synthesized rules per experiment_type
│   │   │
│   │   ├── schemas/
│   │   │   ├── __init__.py
│   │   │   ├── hypothesis.py
│   │   │   ├── pipeline.py          # + data field in SSE events
│   │   │   ├── plan.py
│   │   │   ├── score.py
│   │   │   ├── feedback.py
│   │   │   └── recommendation.py
│   │   │
│   │   ├── routers/
│   │   │   ├── __init__.py
│   │   │   ├── hypotheses.py
│   │   │   ├── pipeline.py          # SSE buffers events, progressive data
│   │   │   ├── feedback.py          # + triggers synthesis when threshold met
│   │   │   └── recommendations.py
│   │   │
│   │   ├── agents/
│   │   │   ├── __init__.py
│   │   │   ├── base.py
│   │   │   ├── hypothesis_parser.py  # + quality validation
│   │   │   ├── literature_qc.py      # FIXED — single call, no agentic loop
│   │   │   ├── experiment_planner.py  # + web_search for protocol grounding
│   │   │   ├── scorer.py             # + enriched context (full validation, protocol)
│   │   │   ├── recommender.py
│   │   │   └── synthesis.py          # NEW — distill corrections into domain rules
│   │   │
│   │   ├── orchestrator/
│   │   │   ├── __init__.py
│   │   │   ├── pipeline.py           # + progressive SSE data, synthesis trigger
│   │   │   └── sse_manager.py        # + event buffering for late subscribers
│   │   │
│   │   ├── services/
│   │   │   ├── __init__.py
│   │   │   └── feedback_store.py     # + get_domain_rules, synthesis orchestration
│   │   │
│   │   └── prompts/
│   │       ├── hypothesis_parser.py
│   │       ├── literature_qc.py
│   │       ├── experiment_planner.py
│   │       ├── scorer.py
│   │       ├── recommender.py
│   │       └── synthesis.py          # NEW
│   │
│   ├── data/                          # SQLite file (dev only, gitignored)
│   ├── requirements.txt
│   └── .env.example
│
├── frontend/
│   ├── src/
│   │   ├── main.jsx
│   │   ├── App.jsx
│   │   ├── index.css
│   │   │
│   │   ├── pages/
│   │   │   ├── SingleMode.jsx        # Progressive: QC appears first, then plan
│   │   │   └── PIMode.jsx
│   │   │
│   │   ├── components/
│   │   │   ├── layout/
│   │   │   │   └── Header.jsx
│   │   │   ├── input/
│   │   │   │   ├── HypothesisInput.jsx  # + quality warning display
│   │   │   │   └── BatchUpload.jsx
│   │   │   ├── qc/
│   │   │   │   ├── NoveltyBadge.jsx
│   │   │   │   └── QCResult.jsx
│   │   │   ├── plan/
│   │   │   │   ├── ExperimentPlan.jsx   # Lazy-loads ReviewModal
│   │   │   │   ├── ProtocolSection.jsx
│   │   │   │   ├── MaterialsTable.jsx
│   │   │   │   ├── BudgetBreakdown.jsx
│   │   │   │   ├── TimelineView.jsx
│   │   │   │   └── ValidationSection.jsx
│   │   │   ├── scoring/
│   │   │   │   ├── ScoreCard.jsx
│   │   │   │   └── RankingTable.jsx
│   │   │   ├── dashboard/
│   │   │   │   ├── ProgressPanel.jsx
│   │   │   │   ├── ConstraintControls.jsx
│   │   │   │   └── RecommendationPanel.jsx
│   │   │   └── feedback/
│   │   │       ├── ReviewModal.jsx
│   │   │       ├── SectionAnnotator.jsx
│   │   │       └── RatingWidget.jsx
│   │   │
│   │   ├── hooks/
│   │   │   ├── useSSE.js             # + auto-reconnect on error
│   │   │   └── usePipeline.js        # + progressive QC/plan display from SSE data
│   │   │
│   │   ├── store/
│   │   │   └── usePipelineStore.js   # + qcResults, planResults maps
│   │   │
│   │   ├── services/
│   │   │   └── api.js                # Deployment-aware base URL
│   │   │
│   │   └── utils/
│   │       └── formatters.js
│   │
│   ├── index.html
│   ├── vite.config.js
│   ├── tailwind.config.js
│   ├── postcss.config.js             # NEW — required for Tailwind in Vite
│   └── package.json
│
└── README.md
```

---

## Build Order (unchanged)

1. `01_backend_foundation` → 2. `02_agents` → 3. `03_orchestrator` → 4. `04_api_routers` → 5. `05_frontend_foundation` → 6. `06_frontend_plan_display` → 7. `07_frontend_pi_dashboard` → 8. `08_frontend_feedback` → 9. `09_deployment`

---

## Key Cross-System Contracts

### SSE Event Schema (v2 — now carries data)

```json
{
  "type": "progress | session_complete",
  "session_id": "uuid",
  "hypothesis_id": "uuid | null",
  "status": "queued | parsing | parsed | qc_running | qc_done | planning | plan_done | scoring | complete | failed",
  "message": "optional string",
  "data": null | { ... }
}
```

`data` is populated for these statuses:
- `parsed` → `{ hypothesis_quality, quality_issues, experiment_type }`
- `qc_done` → full QC result `{ novelty_signal, references, evidence_score, cited_gaps }`
- `plan_done` → full plan `{ protocol, materials, budget, timeline, validation }`
