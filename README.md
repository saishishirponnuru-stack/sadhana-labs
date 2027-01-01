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
│   ├── app/                 # FastAPI, evidence/planning logic, and typed APIs
│   └── tests/
├── docs/
│   ├── BUILD_STATE.md       # Phase resume point and evidence log
│   ├── DESIGN.md
│   ├── MASTER_SPEC.md       # Supplied implementation contract
│   ├── PERFORMANCE.md
│   ├── performance/         # Compact Phase 4 Lighthouse lab record
│   ├── ROADMAP.md
│   ├── SPEC.md
│   └── screenshots/         # Local Phase 4 landing captures
├── evals/                   # Reserved for later evaluation phases
├── frontend/
│   ├── public/
│   ├── e2e/                 # Mocked Playwright user flows
│   └── src/                 # Landing, auth, onboarding, drills, revision, app shell
└── supabase/
    ├── migrations/          # Database schema and row-level security
    ├── tests/               # pgTAP database checks
    ├── config.toml
    └── seed.sql             # Explicitly labeled local DEMO identity + taxonomy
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

Start the local database with the Supabase CLI, then apply migrations and the labeled local seed:

```powershell
npm exec --yes --package=supabase -- supabase start
npm exec --yes --package=supabase -- supabase db reset
```

The installed Supabase CLI only accepts PostgreSQL 15 or 17 locally, so the local config uses 17 while PostgreSQL 16 remains the planned hosted target. Set `DATABASE_URL` in the local backend environment to the printed local PostgreSQL connection string. The API exposes health, profile/target, skills/claims, evidence history, and deterministic daily-plan endpoints. Provider-backed workflows remain disabled until configured. For local sign-in, choose the explicitly labeled DEMO option; the backend fixture identity only works in non-production `AUTH_MODE=fixture` and the local seed contains no claimed skills, evidence events, targets, deadlines, or scores. Supabase email/Google/GitHub auth requires a configured local or hosted Supabase project.

## Phase status

**Phases 0–7 are complete locally.** Phase 4 adds the Practice Loop landing prototype with an interactive desktop scene and complete static mobile, reduced-motion, and no-WebGL alternatives. Local desktop/mobile captures are [practice-loop-desktop.png](docs/screenshots/practice-loop-desktop.png) and [practice-loop-mobile.png](docs/screenshots/practice-loop-mobile.png). Phase 4 Lighthouse and frame-budget measurements are lab results, not field data. Phase 5 adds LeetCode metadata sync, explicit confirmation/import, daily challenge status, and a submission-based streak. The provider flag defaults off; its public GraphQL contract is undocumented and has not been live-verified, and a username does not establish account ownership. Manual/imported records remain explicitly self-reported. Phase 6 adds 50 authored Python drills, a CodeMirror workspace, separate visible runs and hidden-test judged submissions, integrity-aware evidence, and FSRS revision reviews. The local sandbox defaults to disabled; Modal/E2B execution is not live-configured or independently verified. Phase 7 adds explicit selected-repository GitHub access, bounded secret-aware indexing, commit/line citations, and user/repository-filtered hybrid retrieval. GitHub and Gemini have not been configured or exercised against real accounts or repositories; only clearly labeled fixtures and local database tests have been used. External Supabase providers are not configured.

**Not built yet:** full dashboard, PlacementIntelligenceAgent orchestration, mock interviews, project-defense sessions, company intelligence, deployed services, and production evaluations. The app does not invent activity, skills, streaks, approvals, targets, deadlines, or placement outcomes. LeetCode live sync and sandbox execution are disabled by default and remain unverified against external services. GitHub indexing and semantic retrieval are implemented but require owner-provided GitHub and Gemini configuration; retrieval recall on real repositories is not measured. The screenshots are local prototype captures, not product or deployment claims.

See the [v1.0 product spec](docs/SPEC.md), [visual identity](docs/DESIGN.md), and [phase roadmap](docs/ROADMAP.md). Planned, simulated, fixture, and unverified behavior must remain clearly labeled as such.
