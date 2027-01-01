# Build State

**Current phase:** Phase 1 — protocol and monorepo foundation
**Status:** Verified locally; commit pending
**Resume point:** Create the Phase 1 commit, record it, then start Phase 2 migrations/evidence engine.

## Baseline

- Starting commit: `3a998b8529f3777140abdb56b7d53724f8de9168` (`docs: lock Sadhana Labs v1 spec and roadmap`)
- Starting worktree: clean.
- Existing remote: none.
- Phase 0 documents and placeholder structure exist; no application code existed at start.

## Phase checklist

- [x] Phase 1 — Protocol and monorepo foundation
- [ ] Phase 2 — Database and evidence engine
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

## Decisions log

- The supplied master specification supersedes the earlier Phase-0-only implementation scope. Preserve the existing Phase 0 commit; do not amend it.
- Keep all work local. Never place secrets in source or commit them. External account-backed capabilities remain disabled or clearly labeled fixtures until configured.
- The master prompt's Phase 3 dashboard-shell wording and Phase 4 “before any dashboard build-out” gate are reconciled as: Phase 3 may establish route/state placeholders only; substantive dashboard UI waits until Phase 4's landing performance/accessibility gate passes.
- The default environment reports Node 24.16.0 and Python 3.14.6. Node 22.24.0 was fetched through npm exec and used for a successful production build; `uv` uses the installed Python 3.12.0 for the project.
- No external account has been connected and no deployment has been verified.
- The master prompt adds implementation constraints and budgets that refine the original Phase 0 docs; those existing docs are included in this phase and updated to stay consistent. `docs/DESIGN.md` now points to the master performance budgets rather than retaining a conflicting initial bundle target.
- The scaffold file plan is expanded to include the Vite template's app/node TypeScript configs, its Oxlint config, and the four individually generated shadcn components requested in Phase 1. This is the exact planned addition; unused Vite demo assets will not be retained.
- Add `frontend/src/App.test.tsx` and `frontend/src/test-setup.ts` to the plan because the Phase 1 build gate requires a runnable frontend test command, not only lint/typecheck/build.
- Add `backend/tests/test_security.py` to cover the local-only fixture identity guard and production boot prohibition.

## Phase log

| Phase | Result | Tests/build | Performance | Commit | Blockers |
|---|---|---|---|---|---|
| 0 | Complete before this build request | Repository checks passed | Not applicable | `3a998b8529f3777140abdb56b7d53724f8de9168` | None |
| 1 | Verified locally; commit pending | Frontend lint/typecheck/test/build pass; backend Ruff/mypy/pytest pass; browser routes and API health verified | Production JS 259,984 B raw / 70,664 B Brotli; CSS 34,554 B raw / 6,137 B Brotli. Lab Lighthouse/FPS not measured | Pending | None for local foundation; no Supabase CLI or remote configured |

## Owner actions needed

None confirmed for the local Phase 1 foundation. Before provider-backed features can be enabled, provide/configure only the keys required for the selected provider in `.env.example`; do not commit them. Record exact missing variables, setup steps, and affected feature here as those phases are reached.

## Known failures and exact next step

- Initial frontend test had a heading-name mismatch and was corrected to accommodate the rendered line break.
- Initial TypeScript build found `baseUrl` removed by TypeScript 7; removed it while retaining paths-relative alias config and the build now passes.
- Initial shadcn initialization lacked a root path alias; added the alias, selected the Vite/Base/Nova preset explicitly, and generated requested components.
- Next: run final file/secret/code checks, commit Phase 1, record the resulting hash, then begin Phase 2 migrations/evidence engine.
