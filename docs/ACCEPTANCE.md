# Final Acceptance Checklist (Phase 12)

Honest mapping of `docs/MASTER_SPEC.md` §16 requirements to repository evidence.

| Requirement | Evidence | Status |
|---|---|---|
| Claimed vs demonstrated + evidence immutability | `supabase/migrations/20270101000000_initial_schema.sql`, `backend/tests/test_proficiency.py`, pgTAP | `done` |
| Daily planner rationale | `backend/app/domain/planner.py`, `backend/tests/test_api_plans.py` | `done` |
| LeetCode sync/daily/streak/degradation | `backend/app/api/leetcode.py`, `backend/tests/test_api_leetcode.py`, `frontend/e2e/leetcode.spec.ts` | `partial` (live GraphQL disabled by default) |
| DSA judging + sandbox safety | `backend/app/api/drills.py`, `backend/app/providers/sandbox.py`, 50-problem seed | `partial` (`SANDBOX_PROVIDER=disabled` locally) |
| GitHub grounding + citations + secret quarantine | `backend/app/services/github_indexer.py`, `supabase/migrations/20270101000004_github_indexing.sql`, `backend/tests/test_github_indexer.py` | `partial` (recall@10 unmeasured without real repo/Gemini key) |
| PlacementIntelligenceAgent + HITL + quota degrade | `backend/app/domain/agent.py`, `backend/app/domain/agent_graph.py` (LangGraph `StateGraph` + `interrupt()`/`Command`), `backend/app/api/agent.py`, `backend/tests/test_agent_graph.py`, `frontend/src/pages/AgentPage.tsx` | `partial` (live Postgres checkpointer adapter pending `DATABASE_URL`) |
| Mocks / project defense scoring & citations | `backend/app/domain/mocks.py`, `backend/app/api/mocks.py`, `backend/tests/test_mocks.py` | `done` (backend API + deterministic rubric; UI deferred) |
| Company JD gap + SSRF guard | `backend/app/domain/companies.py`, `backend/app/api/companies.py`, `backend/tests/test_companies_notifications.py` | `done` (backend API; live URL fetch deferred) |
| Notifications + 21:00 IST default reminder | `backend/app/domain/notifications.py`, `backend/tests/test_companies_notifications.py` | `done` (email provider flag off by default) |
| Analytics basis labels + export/delete | `backend/app/api/account.py`, `backend/tests/test_account_and_evals.py` | `done` |
| Golden eval suite (30 cases) | `backend/tests/test_account_and_evals.py` | `done` |
| PWA manifest (no service worker) | `frontend/public/manifest.webmanifest` | `done` |
| Auth / RLS / BOLA | `backend/app/core/security.py`, `supabase/tests/database_test.sql` (33 pgTAP tests) | `done` (local); hosted Supabase not configured |
| Motion / 3D gate numbers | `docs/PERFORMANCE.md` (59.9 fps desktop, p95 16.8 ms; 59.9 fps mobile static fallback, no WebGL) | `done` |
| Global CSS budget (<= 45 KB raw) | `44.98 kB` raw / `9.34 kB` gzip (`vite build`) | `done` |
| Deployment configs | `backend/Dockerfile`, `render.yaml`, `frontend/vercel.json` | `done` (configs ready; live deployment **not claimed**) |
| Live external deployment & smoke test | No Render/Vercel/Supabase prod credentials configured | `blocked` (owner action) |

## Owner actions needed

- **Hosted Supabase:** set `VITE_SUPABASE_URL`, `VITE_SUPABASE_PUBLISHABLE_KEY`, `SUPABASE_URL`, `SUPABASE_SECRET_KEY`, `DATABASE_URL`, `AUTH_MODE=jwt`.
- **LLM & LangSmith (optional):** set `GEMINI_API_KEY`, `GEMINI_DEFAULT_MODEL`, `GEMINI_QUALITY_MODEL`, `GEMINI_EMBEDDING_MODEL`, `LANGCHAIN_TRACING_V2`, `LANGCHAIN_API_KEY`, `LANGCHAIN_PROJECT`.
- **GitHub indexing:** set `TOKEN_ENCRYPTION_KEY` (32 random bytes base64url) and connect a read-only fine-grained PAT in Projects UI.
- **Sandbox execution (optional):** set `SANDBOX_PROVIDER=modal` (`MODAL_TOKEN_ID`, `MODAL_TOKEN_SECRET`) or `SANDBOX_PROVIDER=e2b` (`E2B_API_KEY`).
- **LeetCode sync (optional):** set `LEETCODE_ENABLED=true` after reviewing the undocumented GraphQL contract.
- **Deployment:** push migrations via Supabase CLI, deploy `backend/` via `render.yaml`, deploy `frontend/` via Vercel.
