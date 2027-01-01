# Sadhana Labs

> An agentic, evidence-based placement intelligence platform that evaluates demonstrated skills, defends real GitHub projects, and orchestrates adaptive interview preparation.

**Sadhana** means disciplined, deliberate practice. **Labs** is the engineering and testing environment where that practice is measured and improved.

## What makes it different

1. **Claimed vs. demonstrated proficiency:** self-reported skills stay separate from assessed evidence in the append-only `skill_evidence` ledger.
2. **Placement intelligence orchestration:** a planned `PlacementIntelligenceAgent` coordinates Career Intelligence, DSA Coach, Interviewer, Project Defense, Learning Planner, and Company Intelligence.
3. **Grounded project defense:** planned answers must cite authorized, real repository evidence or clearly abstain.
4. **Adaptive practice:** deterministic daily priorities will use evidence-backed skill needs, revision state, and explicitly supplied deadlines.

## Planned v1.0 stack

- **Frontend:** Vite, React, TypeScript, Tailwind CSS v4, shadcn/ui; Node 22 LTS
- **Backend:** FastAPI, Python 3.12, Pydantic v2, `uv`
- **Orchestration:** LangGraph with PostgreSQL checkpointing
- **Database/auth/storage:** Supabase PostgreSQL 16, pgvector, full-text search, Supabase Auth and Storage
- **Models/evaluations:** Gemini structured outputs and embeddings; optional LangSmith
- **Sandbox/hosting:** Modal primary with E2B alternate; planned Vercel frontend and Render backend

These are selected technologies, not claims of connected accounts or deployed services.

## Repository structure

```text
.
├── .github/workflows/ci.yml
├── AGENTS.md
├── backend/
│   ├── app/                 # FastAPI foundation and health endpoints
│   └── tests/
├── docs/
│   ├── BUILD_STATE.md       # Phase resume point and evidence log
│   ├── DESIGN.md
│   ├── MASTER_SPEC.md       # Supplied implementation contract
│   ├── PERFORMANCE.md
│   ├── ROADMAP.md
│   └── SPEC.md
├── evals/                   # Reserved for later evaluation phases
├── frontend/
│   ├── public/
│   └── src/                 # Vite React app foundation and UI primitives
└── supabase/
    └── config.toml
```

## Run locally

Use Node 22 and Python 3.12 as pinned by the project.

```powershell
Set-Location frontend
npm ci
npm run dev
```

In another terminal:

```powershell
Set-Location backend
uv sync --locked --all-groups
uv run fastapi dev app/main.py --host 127.0.0.1 --port 8000
```

The API exposes `/health` and `/health/ready`. Readiness reports configured provider flags; false flags are expected until local services/credentials are configured. The frontend is an honest foundation placeholder; it does not display fixture user metrics.

## Phase status

**Current phase: Phase 1 — protocol and monorepo foundation.** Local lint, typecheck, unit-test, build, and API-health checks pass. The measured bundle baseline and unverified environments are recorded in [docs/PERFORMANCE.md](docs/PERFORMANCE.md) and [docs/BUILD_STATE.md](docs/BUILD_STATE.md).

**Not built yet:** database migrations, the evidence engine, daily planner, real authentication, onboarding, dashboard features, 3D landing experience, provider-backed LeetCode/GitHub/LLM/sandbox integrations, deployed services, and production evaluations. No user skills, scores, target companies, deadlines, screenshots, testimonials, or deployment claims are included.

See the [v1.0 product spec](docs/SPEC.md), [visual identity](docs/DESIGN.md), and [phase roadmap](docs/ROADMAP.md). Planned, simulated, fixture, and unverified behavior must remain clearly labeled as such.
