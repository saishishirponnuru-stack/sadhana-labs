# Sadhana Labs

> An agentic, evidence-based placement intelligence platform that evaluates demonstrated skills, defends real GitHub projects, and orchestrates adaptive interview preparation.

**Sadhana** means disciplined, deliberate practice. **Labs** is the engineering and testing environment where that practice is measured and improved.

## What makes it different

1. **Claimed vs. demonstrated proficiency:** self-reported skills stay distinct from demonstrated evidence. Demonstrated proficiency is derived from an immutable `skill_evidence` event log, written only by coding drills, mock interviews, and project-defense sessions.
2. **Placement intelligence orchestration:** a planned hierarchical `PlacementIntelligenceAgent` coordinates Career Intelligence, DSA Coach, Interviewer, Project Defense, Learning Planner, and Company Intelligence agents.
3. **Grounded project defense:** planned answers must be supported by evidence from the user's real GitHub repositories rather than invented project claims.
4. **Adaptive daily practice:** priorities are planned from evidenced weak skills, spaced revision, and user-provided recruitment deadlines.

## Planned v1.0 stack

- **Frontend:** React, TypeScript, Tailwind CSS, shadcn/ui; planned hosting on Vercel
- **Backend:** FastAPI, Python 3.12, Pydantic v2; planned hosting on Render
- **Orchestration:** LangGraph with PostgreSQL checkpointing
- **Database and vectors:** PostgreSQL 16 with pgvector and full-text search; planned Supabase
- **Auth and storage:** Supabase Auth and Supabase Storage
- **LLM and evaluations:** Gemini API structured outputs and LangSmith

These are specification choices, not deployed or verified integrations.

## Repository structure

```text
.
├── backend/       # Placeholder for a later implementation phase
├── docs/
│   ├── DESIGN.md
│   ├── ROADMAP.md
│   └── SPEC.md
├── evals/         # Placeholder for a later evaluation phase
└── frontend/      # Placeholder for a later implementation phase
```

## Phase status

**Current phase: Phase 0 — specification and repository foundation.**

**Not built yet:** there is no application code, working agent, API, database schema or migration, frontend, evaluation harness, deployment, or connected external account. No user evidence, skills, target companies, or recruitment deadlines are included in this repository.

See [the v1.0 specification](docs/SPEC.md) and [the phased roadmap](docs/ROADMAP.md) for planned behavior and acceptance gates. Planned, simulated, and unverified behavior must remain clearly labeled as such.
