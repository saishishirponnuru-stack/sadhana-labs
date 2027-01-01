# Build State

**Current phase:** Phase 3 — auth, onboarding, dashboard shell
**Status:** Not started
**Resume point:** Write the Phase 3 exact file plan, then implement the auth/onboarding slice without building out dashboard views before the Phase 4 gate.

## Baseline

- Starting commit: `3a998b8529f3777140abdb56b7d53724f8de9168` (`docs: lock Sadhana Labs v1 spec and roadmap`)
- Starting worktree: clean.
- Existing remote: none.
- Phase 0 documents and placeholder structure exist; no application code existed at start.

## Phase checklist

- [x] Phase 1 — Protocol and monorepo foundation
- [x] Phase 2 — Database and evidence engine
- [ ] Phase 3 — Auth, onboarding, dashboard
- [ ] Phase 4 — 3D landing prototype (hard gate)
- [ ] Phase 5 — LeetCode connect and sync
- [ ] Phase 6 — DSA coach, sandbox, and revision
- [ ] Phase 7 — GitHub indexing and hybrid RAG
- [ ] Phase 8 — PlacementIntelligenceAgent
- [ ] Phase 9 — Mocks and project defense
- [ ] Phase 10 — Companies, career, learning planner, notifications
- [ ] Phase 11 — Analytics, export/delete, evaluations, hardening
- [ ] Phase 12 — Performance, deployment, and acceptance

## Phase 1 exact file plan

Create or update only these files for the foundation slice:

- `AGENTS.md`
- `README.md`
- `.env.example`
- `.gitignore`
- `docs/SPEC.md`
- `docs/DESIGN.md`
- `docs/ROADMAP.md`
- `docs/MASTER_SPEC.md` (verbatim copy of the supplied specification)
- `docs/BUILD_STATE.md`
- `docs/PERFORMANCE.md`
- `.nvmrc`
- `frontend/.gitignore`
- `frontend/.oxlintrc.json`
- `frontend/package.json`
- `frontend/package-lock.json`
- `frontend/index.html`
- `frontend/vite.config.ts`
- `frontend/tsconfig.json`
- `frontend/tsconfig.app.json`
- `frontend/tsconfig.node.json`
- `frontend/src/main.tsx`
- `frontend/src/App.tsx`
- `frontend/src/index.css`
- `frontend/src/App.test.tsx`
- `frontend/src/test-setup.ts`
- `frontend/components.json`
- `frontend/src/lib/utils.ts`
- `frontend/src/components/ui/button.tsx`
- `frontend/src/components/ui/card.tsx`
- `frontend/src/components/ui/dialog.tsx`
- `frontend/src/components/ui/input.tsx`
- `frontend/public/poster.svg`
- `frontend/public/favicon.svg`
- `backend/pyproject.toml`
- `backend/uv.lock`
- `backend/app/__init__.py`
- `backend/app/main.py`
- `backend/app/core/__init__.py`
- `backend/app/core/config.py`
- `backend/app/core/errors.py`
- `backend/app/core/logging.py`
- `backend/app/core/security.py`
- `backend/app/api/__init__.py`
- `backend/app/api/health.py`
- `backend/tests/test_health.py`
- `backend/tests/test_security.py`
- `supabase/config.toml`
- `.github/workflows/ci.yml`

Generated scaffolder files outside this plan will be reviewed and removed if not needed. If a necessary file changes the plan, record the reason before adding it.

## Phase 2 exact file plan

Create or update only these files for the evidence-engine slice:

- `AGENTS.md`
- `.gitignore` (ignore Supabase CLI's generated local `.branches` state; it is not source or migration data)
- `README.md`
- `.env.example`
- `docs/SPEC.md`
- `docs/ROADMAP.md`
- `docs/BUILD_STATE.md`
- `docs/PERFORMANCE.md`
- `backend/pyproject.toml`
- `backend/uv.lock`
- `backend/app/core/config.py`
- `backend/app/core/security.py`
- `backend/app/domain/__init__.py`
- `backend/app/domain/proficiency.py`
- `backend/app/domain/planner.py`
- `backend/app/domain/revision.py`
- `backend/app/db/__init__.py`
- `backend/app/db/session.py`
- `backend/app/db/repository.py`
- `backend/app/api/skills.py`
- `backend/app/api/plans.py`
- `backend/app/main.py`
- `backend/tests/test_proficiency.py`
- `backend/tests/test_planner.py`
- `backend/tests/test_revision.py`
- `backend/tests/test_api_skills.py`
- `backend/tests/test_api_plans.py`
- `supabase/config.toml`
- `supabase/migrations/20270101000000_initial_schema.sql`
- `supabase/seed.sql`
- `supabase/tests/database_test.sql`
- `.github/workflows/ci.yml`

If pgTAP or query-plan tooling requires an additional exact file, add its path and reason here before creating it.

## Decisions log

- The supplied master specification supersedes the earlier Phase-0-only implementation scope. Preserve the existing Phase 0 commit; do not amend it.
- Phase 1 was committed as `ee849a61e6a61d6dfaa5b1d8a198aadf9de94557`. The worktree was clean before Phase 2 began; keep all changes local.
- Keep all work local. Never place secrets in source or commit them. External account-backed capabilities remain disabled or clearly labeled fixtures until configured.
- The Docker CLI was installed but its daemon was initially stopped; Docker Desktop was launched locally and engine version 29.5.3 is now responsive. Supabase CLI 3.8.0 is available through npm exec without adding a repo dependency.
- The master prompt's Phase 3 dashboard-shell wording and Phase 4 “before any dashboard build-out” gate are reconciled as: Phase 3 may establish route/state placeholders only; substantive dashboard UI waits until Phase 4's landing performance/accessibility gate passes.
- The default environment reports Node 24.16.0 and Python 3.14.6. Node 22.24.0 was fetched through npm exec and used for a successful production build; `uv` uses the installed Python 3.12.0 for the project.
- Backend Phase 2 dependencies are locked: SQLAlchemy async, asyncpg, FSRS, and PyJWT crypto.
- Supabase CLI 3.8.0 rejects PostgreSQL 16 as a local `db.major_version`; local config uses PostgreSQL 17 because that is accepted by the available CLI. The v1 target remains PostgreSQL 16 as specified; this local validation-version difference is not a verified hosted compatibility claim.
- No external account has been connected and no deployment has been verified.
- The master prompt adds implementation constraints and budgets that refine the original Phase 0 docs; those existing docs are included in this phase and updated to stay consistent. `docs/DESIGN.md` now points to the master performance budgets rather than retaining a conflicting initial bundle target.
- The scaffold file plan is expanded to include the Vite template's app/node TypeScript configs, its Oxlint config, and the four individually generated shadcn components requested in Phase 1. This is the exact planned addition; unused Vite demo assets will not be retained.
- Add `frontend/src/App.test.tsx` and `frontend/src/test-setup.ts` to the plan because the Phase 1 build gate requires a runnable frontend test command, not only lint/typecheck/build.
- Add `backend/tests/test_security.py` to cover the local-only fixture identity guard and production boot prohibition.

## Phase log

| Phase | Result | Tests/build | Performance | Commit | Blockers |
|---|---|---|---|---|---|
| 0 | Complete before this build request | Repository checks passed | Not applicable | `3a998b8529f3777140abdb56b7d53724f8de9168` | None |
| 1 | Complete | Frontend lint/typecheck/test/build pass; backend Ruff/mypy/pytest pass; browser routes and API health verified | Production JS 259,984 B raw / 70,664 B Brotli; CSS 34,554 B raw / 6,137 B Brotli. Lab Lighthouse/FPS not measured | `ee849a61e6a61d6dfaa5b1d8a198aadf9de94557` | No remote configured; no external push |
| 2 | Complete | `uv lock --check`, Ruff, mypy, pytest (28 passed); `supabase db reset`; pgTAP (16 passed); fixture-auth API integration including plan persistence and completion guard | Local PG17.12 plans: evidence index scan 0.093 ms; due-revision index scan 0.039 ms; chunk user-scope index scan 0.070 ms. Empty seeded tables; not a production performance result. | `76e248d` | CLI local PostgreSQL 16 unsupported; tested on 17.12 |

## Owner actions needed

No owner action is currently required for the local Phase 2 schema/test work. External providers remain unconfigured. Before enabling a provider-backed feature, list its exact missing environment variable(s), setup step, and affected feature here; never commit secret values.

## Known failures and exact next step

- Initial frontend test had a heading-name mismatch and was corrected to accommodate the rendered line break.
- Initial TypeScript build found `baseUrl` removed by TypeScript 7; removed it while retaining paths-relative alias config and the build now passes.
- Initial shadcn initialization lacked a root path alias; added the alias, selected the Vite/Base/Nova preset explicitly, and generated requested components.
- Supabase CLI 3.8.0 rejected `db.major_version = 16`; quoting it did not change the result. Local config uses accepted PostgreSQL 17, while the locked hosted target remains 16. No hosted compatibility is claimed.
- First pgTAP run had one incorrect expectation that superseded evidence disappear from the history read. The test was corrected: both events remain visible, while the derived summary uses only the superseding event. All 16 database assertions now pass.
- Backend lock check, Ruff, mypy, and all 28 unit/API tests pass. Local API checks verified taxonomy access, claim/evidence separation, plan persistence, and completion requires a linked completed activity.
- `EXPLAIN (ANALYZE, BUFFERS)` confirmed intended indexes on local empty-data query paths. Results are recorded in `docs/PERFORMANCE.md` and are not representative throughput claims.
- Final `supabase db reset` and `supabase test db` pass; the clean DEMO seed contains taxonomy and a labeled identity only, with no claims or evidence events.
- Phase 2 implementation commit: `76e248d` (`feat: evidence engine, proficiency model and daily planner`). The follow-up documentation commit records the hash and hands off to Phase 3.
- Next: write the Phase 3 exact file plan. Provider and hosting accounts remain unconfigured; they are not required for local fixture-auth work.
