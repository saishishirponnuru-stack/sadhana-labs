# Sadhana Labs Build Roadmap

**Status:** Phases 0–7 are complete locally; Phase 8 is next. Later phases are planned. Verified status and evidence live in `docs/BUILD_STATE.md`.

Every phase must be independently runnable, tested, documented, and committed. Fixtures are clearly labeled `DEMO` and may never appear as real user evidence or product results. The detailed implementation contract is `docs/MASTER_SPEC.md`; product, visual, and performance requirements are in `docs/SPEC.md`, `docs/DESIGN.md`, and `docs/PERFORMANCE.md`.

## Phase 0 — Specification and repository foundation

**Scope:** Lock product, design, safety, and roadmap intent. No application code was part of this phase.

**Deliverables:** `docs/SPEC.md`, `docs/DESIGN.md`, this roadmap, honest `README.md`, placeholder `.env.example`, `.gitignore`, and placeholder frontend/backend/docs/evals structure.

**Tests/checks:** Forbidden-name search; secret and application-code scan; complete file list and clean status.

**Exit gate:** Documentation accurately described a planned product and the single Phase 0 foundation commit was created.

## Phase 1 — Protocol and monorepo foundation

**Scope:** Create the always-on contributor protocol and runnable local Vite frontend/FastAPI backend. Provider integrations remain disabled; no feature data is fabricated.

**Deliverables:** `AGENTS.md`, `docs/MASTER_SPEC.md`, `docs/BUILD_STATE.md`, `docs/PERFORMANCE.md`; Node 22 + Vite React/TypeScript/Tailwind v4/shadcn setup; FastAPI/Pydantic settings, health endpoints, error envelope, CORS, structured logs, rate-limit and fixture-auth foundations; Supabase local config; CI; complete `.env.example` with empty secrets and safe development flags.

**Tests:** Frontend lint, typecheck, unit test, production build; backend Ruff, mypy, pytest; `/health` and `/health/ready`; production rejects fixture auth; verify no secrets and no generated demo assets.

**Exit gate:** Both applications run locally without external credentials; all local checks pass; frontend baseline is recorded honestly. Remote publishing is not required for local verification.

**Commit:** `feat: monorepo foundation and build protocol`

## Phase 2 — Database and evidence engine

**Scope:** Implement Supabase migrations/RLS and deterministic proficiency, revision, and daily-planning domain logic.

**Deliverables:** Global skill taxonomy; per-user claims and derived state; append-only evidence and correction linkage; RLS and indexes; Beta proficiency model/decay; FSRS state/review log; deterministic daily planner and rationale; DEMO-only local seed; typed skills/evidence/plan API.

**Tests:** `supabase db reset`; pgTAP RLS tests; no authenticated evidence update/delete; prior/single result/decay/integrity/cap/replay tests; duplicate/idempotency and unauthorized access; planner ordering, minute budget, absent data, deadlines, revision rules; EXPLAIN evidence for hot queries.

**Exit gate:** A reproducible migration reset plus unit/RLS/contract suites prove that claims never create evidence and DEMO records cannot enter real-user paths.

**Commit:** `feat: evidence engine, proficiency model and daily planner`

## Phase 3 — Auth, onboarding, dashboard shell

**Scope:** Add Supabase Auth and resumable onboarding. Only the route and data-backed shell for the dashboard may be established; substantive dashboard build-out waits for Phase 4's hard gate.

**Deliverables:** Email/Google/GitHub identity sign-in when Supabase is configured, PKCE callback, visibly labeled fixture-auth fallback only for local development, profile/target/claimed-skill intake, optional provider connection steps, settings, minimal data-backed dashboard shell, and empty/loading/error states. Claims remain user-reported and never create evidence.

**Tests:** JWT signature/issuer/audience/expiry/subject checks; production fixture-mode boot rejection; protected-route behavior; onboarding persistence/resume; claimed updates do not add evidence; mocked Playwright login/onboarding/dashboard-shell flow; keyboard accessibility spot check.

**Exit gate:** Authentication boundaries and onboarding flow pass tests, and the dashboard remains a data-backed shell with no fabricated metrics until the Phase 4 gate passes. No external auth provider is claimed configured by local DEMO testing. **Status:** Complete locally; provider-backed sign-in remains unverified.

**Commit:** `feat: auth, onboarding and dashboard`

## Phase 4 — 3D landing prototype (hard gate)

**Scope:** Build the cinematic Practice Loop landing experience and its Claim → Prove → Defend → Plan → Place narrative. This is not permission to build out dashboard views.

**Deliverables:** Lazy React Three Fiber scene, GSAP ScrollTrigger/Lenis choreography, kinetic type, SVG poster/fallback, quality tiers and optional development FPS overlay. Planned capabilities are labeled planned; schematic nodes never imply real user data.

**Tests:** Lighthouse budgets under the recorded Moto G Power Slow 4G/4× CPU setup; desktop/mobile FPS, p95 frame time, draw calls, triangle counts, bundle size; reduced-motion, 360px, keyboard, no-WebGL, save-data and fallback checks; manual screenshot review.

**Exit gate:** All landing performance/accessibility budgets in `docs/PERFORMANCE.md` pass and results are recorded. Simplify or remove effects on failure. Only after passing may full dashboard UI be built.

**Commit:** `feat: practice loop 3d landing`

**Status:** Complete locally. Desktop 3D and static mobile/reduced-motion/coarse-pointer/no-WebGL states are covered by Playwright. See `docs/PERFORMANCE.md` and the local screenshots for measured evidence.

## Phase 5 — LeetCode connect and sync

**Status:** Complete locally. The provider contract remains undocumented and unverified; sync remains off by default.

**Scope:** Add optional defensive public metadata sync, explicit manual confirmation/import, daily challenge status, submission-derived streaks, and evidence derivation. No passwords, session cookies, auto-submit, statements, editorials, or solution scraping. The public GraphQL endpoint is undocumented; `LEETCODE_ENABLED` remains false by default and a username does not prove account ownership.

**Deliverables:** Bounded public metadata adapter, explicit manual JSON/CSV import, kill switch, persisted sync-job/status records, five-minute daily challenge cache for connected accounts, 60-second per-user sync cooldown, stale-job recovery on retry, duplicate suppression, append-only accepted-submission evidence, timezone-based streak, daily challenge confirmation UI, onboarding connection step, and honest disabled/stale/degraded states. The app never asks for credentials or stores statement/editorial/solution content.

**Tests:** Sanitized HTTP contract fixtures; duplicate accepted-submission handling; timeouts/schema/HTML/provider errors create no evidence; disabled/stale/manual/disconnected states; cooldown and authorization; database RLS/privilege checks; repeat weight and timezone streak; no credential/cookie fields or copied LeetCode content.

**Exit gate:** Core product remains usable with LeetCode disabled or unavailable; only validated provider-reported accepted metadata and explicit confirmations can produce labeled evidence. Local tests do not claim the undocumented endpoint is live or account ownership verified.

**Commit:** `feat: leetcode sync and daily challenge evidence`

## Phase 6 — DSA coach, sandbox, and revision

**Status:** Complete locally. The authored bank, run/judge separation, evidence gate, and FSRS review flow pass local tests. Remote Modal/E2B execution remains disabled and unverified pending explicit provider configuration and independent isolation review.

**Scope:** Add authored coding drills, judging, a Socratic hint ladder, isolated code execution, and FSRS review queue.

**Deliverables:** 50 original Python problems, CodeMirror 6, run/submit distinction, Modal provider with E2B alternate and disabled mode, server-side verdict parser, quota controls, hint/solution integrity tracking, judged evidence, and revision flow.

**Tests:** Judged-run fixtures; source/time/CPU/memory/output bounds; no sandbox network or injected secrets; provider error creates no evidence; local executor remains unavailable; hidden tests are not returned; hint/solution integrity penalties; FSRS schedule and review log; plan completion requires a judged pass.

**Exit gate:** Local backend/frontend/database/E2E gates pass, and no live execution is enabled until provider configuration and isolation are independently reviewed. A missing provider does not fabricate a verdict or evidence.

**Commit:** `feat: dsa drills with sandboxed judging and revision`

## Phase 7 — GitHub indexing and hybrid RAG

**Status:** Complete locally. Token encryption, fixed-host selected-repository access, secret-aware indexing, explicit embedding consent, commit-grounded citations, and user/repository-scoped hybrid search are covered by local tests. Real-provider indexing and retrieval recall remain unverified.

**Scope:** User-authorized read-only repository access, secret-aware indexing, and access-filtered hybrid retrieval.

**Deliverables:** Fine-grained selected-repository PAT workflow; background incremental indexing; secret/binary/size exclusions; AST-aware chunks and citations; pgvector + full-text SQL search with RRF; optional reranker remains off until measured.

**Tests:** Fixture repo indexing; authorization boundaries; secret quarantine; incremental SHA behavior; user filter inside both retrieval candidate CTEs before limit; citation path/commit accuracy; stale/deleted/disconnected records; recall@10 measurement.

**Exit gate:** Access filtering and secret quarantine pass; retrieval quality and failure/abstention results are recorded. A real repository is indexed only if an owner supplies explicit access.

**Commit:** `feat: github indexing and hybrid rag`

## Phase 8 — PlacementIntelligenceAgent

**Scope:** Add LangGraph orchestration and bounded, typed specialists, with deterministic planning as the fallback.

**Deliverables:** Versioned graph state, PostgreSQL checkpointing in a non-exposed schema, deterministic routing, SSE, idempotent nodes, persisted approval interrupts/resume, quota accounting, optional redacted LangSmith traces.

**Tests:** Routing, typed output validation, interrupt/resume/idempotency, tool allowlists, authz, cancellation, rate/quota/429 degradation, redaction, golden evaluation smoke suite.

**Exit gate:** Runs recover safely, unauthorized tools are unreachable, and LLM/provider failures fall back honestly without fabricating evidence or crashing the core app.

**Commit:** `feat: placement intelligence agent with hitl approvals`

## Phase 9 — Mocks and project defense

**Scope:** Add text-first mock sessions and repository-grounded project defense; only completed, assessed sessions may append their evidence.

**Deliverables:** Streaming mock lifecycle, versioned rubrics/reports, cited defense questions and answers, evidence linkage, evaluation cases.

**Tests:** Session lifecycle; scoring-to-evidence rules; citation precision; insufficient/conflicting evidence abstention; prompt injection in repository text; abandoned sessions create no evidence; LLM assessment is labeled.

**Exit gate:** Golden cases demonstrate source-backed answers and reliable abstention; no unsupported project claim is presented as fact.

**Commit:** `feat: mock interviews and grounded project defense`

## Phase 10 — Companies, career, learning planner, notifications

**Scope:** Add user-selected company/JD intelligence, readiness summaries, weekly planning, and reminders.

**Deliverables:** SSRF-guarded JD URL/paste flow, quoted skill extraction, evidence-based gap view, career summaries, notification inbox/preferences, scheduled reminder job.

**Tests:** SSRF/private-address rejection and response limits; extraction quote provenance; gap calculations and confidence; deadline changes; reminder timezone/quiet hours; no assumed company/deadline; disabled email provider behavior.

**Exit gate:** Company facts and extracted requirements are source-linked; absent evidence and provider failure are explicit; no unapproved external communication is sent.

**Commit:** `feat: company intelligence and adaptive planning`

## Phase 11 — Analytics, export/delete, evaluations, hardening

**Scope:** Add evidence-based analytics, data controls, dev diagnostics, complete golden evaluations, and security/accessibility hardening.

**Deliverables:** Charts with `n`, confidence, and date basis; account/repository deletion and export; RLS/BOLA and security checklist; nightly evaluation workflow; PWA manifest/icons only.

**Tests:** Export/delete/purge coverage; analytics rebuild from evidence; no vanity/fake metrics; OWASP/API authz checklist; dependency/secret scans; full golden evaluation; accessibility audit.

**Exit gate:** Data controls and security tests pass; every evaluation is labeled synthetic/curated/consented and metrics are reported with provenance.

**Commit:** `feat: analytics, data controls and evaluation suite`

## Phase 12 — Performance, deployment, and acceptance

**Scope:** Ratchet performance budgets, deploy only when external accounts are available, and map every v1.0 acceptance criterion to evidence.

**Deliverables:** Lighthouse/size-limit CI gates; staging load-test results; Docker/Render/Vercel/Supabase configuration; honest operations/deployment docs; final acceptance map and not-done list.

**Tests:** Full CI, security suite, load/failure tests, backup/restore where configured, health smoke tests, landing/app bundles, final `docs/PERFORMANCE.md`.

**Exit gate:** Each requirement maps to a test/file/measurement/verified URL or is explicitly partial/blocked with an owner action. No deployment claim is made without verification.

**Commit:** `chore: performance hardening, deployment and acceptance`
