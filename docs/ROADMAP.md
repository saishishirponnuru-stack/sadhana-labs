# Sadhana Labs Phase Roadmap

**Status:** Phase 0 is the only completed phase. All future phases below are planned and unverified.

Every phase is independently testable and committable. A later phase may not treat synthetic fixtures, simulated integrations, or unverified outputs as real user activity or evidence. Test fixtures must be clearly labeled and isolated from real-user records.

## Phase 0 — Specification and repository foundation

**Scope:** Define v1.0 behavior and create a clean repository foundation. No application features.

**Deliverables:** `docs/SPEC.md`, `docs/DESIGN.md`, this roadmap, honest `README.md`, `.gitignore`, placeholder `.env.example`, and frontend/backend/docs/evals skeleton.

**Tests/checks:** Search the repository for the forbidden name; inspect all files for secrets and application code; verify the complete file list and Git status.

**Exit gate:** Specification, phases, non-goals, safety constraints, and open decisions are documented; only placeholders and documentation exist; one foundation commit is created.

## Phase 1 — Evidence ledger and daily priorities

**Scope:** The smallest vertical slice that proves the core differentiator: separate claimed skills from demonstrated skills, append eligible `skill_evidence`, and return explainable daily priorities through a minimal `PlacementIntelligenceAgent`. Use deterministic planning; no LLM is required to rank priorities.

**Deliverables:** Minimal backend/domain model and persistence for claims, eligible activity completion, append-only evidence and derived skill state; versioned deterministic priority function; minimal orchestrator/API returning prioritized activities, rationale, provenance, and insufficient-data states; focused contract documentation.

**Tests:** Claim/evidence separation; no assessment without eligible completed activity; append-only correction and duplicate/idempotency behavior; no evidence means “not yet assessed”; deterministic plan ordering and traceable rationale; missing skills/deadlines remain absent; authorization/ownership checks.

**Exit gate:** A clean test run proves the complete evidence-to-priority path using explicitly synthetic test fixtures only, while no synthetic fixture can enter real-user data paths. The selected skill taxonomy, assessment rubric/aggregation policy, and initial planning rule parameters are agreed before implementation.

## Phase 2 — 3D landing prototype and performance gate

**Scope:** Build a landing-page prototype that expresses The Practice Loop and the Claim -> Prove -> Defend -> Plan -> Place narrative. This is a prototype only, not the full product dashboard. It may use only schematic/illustrative evidence states, never fabricated user metrics or simulated results presented as real. Any capability planned for a later phase must be labeled as planned, not presented as working.

**Deliverables:** Responsive React Three Fiber prototype with GSAP ScrollTrigger and Lenis motion; claimed-skill hollow ghost nodes and demonstrated-skill solid signal-green nodes with non-color distinctions; semantic narrative content; reduced-motion, mobile, and no-WebGL static fallbacks; documented performance measurements against `docs/DESIGN.md` budgets.

**Tests:** Keyboard and assistive-technology access to content and controls; reduced-motion behavior; mobile and WebGL-disabled fallback; content availability before 3D initialization; performance budgets on the documented reference mobile setup; verify animation cannot block reading, scrolling, or input; verify later-phase capabilities are not presented as implemented.

**Exit gate:** All budgets and fallback/accessibility checks in `docs/DESIGN.md` pass and results are recorded. If any budget fails, retain the static fallback and tune or remove motion. Do not begin the full dashboard before this gate passes.

## Phase 3 — Evidence dashboard

**Scope:** Build the full, calmer usability-first product dashboard on top of the Phase 1 evidence and daily-priority API, using the shared identity without landing-page spectacle.

**Deliverables:** Accessible dashboard views for actual claims, evidence history, derived skill status, and daily priorities with rationale and source links; explicit empty, loading, insufficient-data, and error states.

**Tests:** Contract and integration tests against the Phase 1 API; empty evidence remains “not yet assessed”; displayed evidence and priorities trace to real persisted records; no fixtures or generated sample metrics are displayed as real; keyboard, responsive, contrast, and screen-reader checks.

**Exit gate:** Dashboard states are backed by authorized API data and preserve the claim/evidence distinction; the Phase 2 performance gate is recorded as passing before dashboard implementation begins.

## Phase 4 — Practice activities and evidence assessment

**Scope:** Build coding-drill and mock-interview workflows that can produce evidence only after explicit completion and rubric assessment. Project defense is not yet enabled as an evidence source.

**Deliverables:** Activity lifecycle, versioned rubrics, assessment provenance, user review surfaces, and safe session/event APIs.

**Tests:** Lifecycle transitions; incomplete/abandoned session behavior; rubric schema/version handling; event provenance/idempotency; invalid evidence-source rejection; no implied score for missing dimensions.

**Exit gate:** Both activity types pass lifecycle and evidence-integrity tests, with assessments and any model assistance visibly labeled and auditable.

## Phase 5 — Repository connection and grounded project defense

**Scope:** User-authorized repository ingestion and a read-only project-defense workflow grounded in actual repository snapshots.

**Deliverables:** Scoped GitHub authorization, repository snapshot/index lifecycle, source citations, retrieval and abstention behavior, prompt-injection defenses, disconnect/deletion flow.

**Tests:** Permission enforcement; citation path/commit accuracy; unsupported/conflicting claim abstention; stale/deleted repository handling; secret exclusion; malicious repository instructions treated as untrusted content.

**Exit gate:** A permissioned test repository and curated fixtures demonstrate citation-backed answers and reliable abstention; no answer presents an inference as a repository fact.

## Phase 6 — Adaptive planning and spaced revision

**Scope:** Extend the deterministic Phase 1 planner with validated revision records, user availability, and explicitly entered recruitment deadlines.

**Deliverables:** Revision scheduling rules, deadline/preferences APIs, versioned priority policy, plan explanations and updates.

**Tests:** Due/overdue revision ordering; absent/edited deadlines; time constraints; deterministic tie-breaking; empty and contradictory inputs; provenance of every priority factor.

**Exit gate:** Planning results are reproducible and explainable, and no default company, deadline, study availability, or skill level is introduced.

## Phase 7 — Career and company intelligence

**Scope:** Add the Career Intelligence and Company Intelligence agents using user-selected goals and source-backed company information.

**Deliverables:** Bounded agent contracts, dated source references, structured outputs, user-selected company workflow, uncertainty disclosure.

**Tests:** Schema validation; source freshness/citations; unknown-company abstention; no invented targets, job openings, or company facts; tool and authorization boundaries.

**Exit gate:** Every factual company output is traceable to an approved dated source, and unverified content is labeled or omitted.

## Phase 8 — Hybrid retrieval and learning planner orchestration

**Scope:** Add PostgreSQL full-text + pgvector retrieval, cross-encoder reranking, and LangGraph orchestration across the implemented specialist agents. The Learning Planner composes the existing deterministic planning service rather than replacing it with free-form model judgment.

**Deliverables:** Versioned chunk/index pipeline, access-filtered hybrid retrieval, reranking interface, LangGraph state/checkpoint handling, observability and redacted evaluation traces.

**Tests:** Retrieval relevance and citation fidelity; user isolation; stale-index behavior; prompt-injection resistance; graph routing/recovery; structured outputs; trace redaction and retention policy.

**Exit gate:** Reviewed evaluation results meet documented thresholds set before test execution; unavailable evidence and dependency failures cause explicit abstention/errors, never success-shaped fabricated output.

## Phase 9 — Sandboxed coding execution

**Scope:** Execute coding-drill submissions in an isolated, resource-limited environment.

**Deliverables:** Ephemeral sandbox, pinned execution images, bounded input/output, operational controls and documented threat model.

**Tests:** Network and host-file access denied; CPU/memory/time/output limits; termination and cleanup; malicious input; cross-session isolation; no credentials or production data exposed.

**Exit gate:** Independent security review and adversarial isolation tests pass before code execution is enabled for users.

## Phase 10 — Human approvals, production hardening, and v1.0 release

**Scope:** Add only explicitly approved consequential integrations, then complete privacy, reliability, accessibility, and release readiness work.

**Deliverables:** Exact-action approval previews and records; consent/export/deletion controls; monitoring, backups, incident response, rate limits, operational runbooks, accessibility and production deployment evidence.

**Tests:** Approval binding/expiry/replay resistance; no-action-without-approval; deletion/export; authorization and security regression suites; backup/restore; load and failure behavior; release build and deployment smoke tests.

**Exit gate:** All v1.0 acceptance criteria in `docs/SPEC.md` pass, external actions remain disabled unless individually approved and tested, and deployment claims are backed by verified deployment evidence.
