# Sadhana Labs v1.0 Specification

**Status:** Product contract for the Phase 1–12 build. Implemented behavior and verification status are recorded in `docs/BUILD_STATE.md`; planned behavior is not a claim of implementation.

## 1. Problem

Campus-placement preparation is fragmented across self-reported skill lists, generic study plans, ungrounded interview practice, and scattered project notes. A claimed skill is not proof of demonstrated proficiency, and a plausible-sounding project answer is not proof that the candidate built or understands the project.

Sadhana Labs will connect practice, evidence, and preparation into a traceable workflow. It will maintain a distinction between what a user claims and what the user has demonstrated, use real repository material when preparing project-defense questions, and turn available evidence into explainable daily practice priorities.

## 2. Users

- **Primary:** a student preparing for 2028 campus placements who wants structured, adaptive practice and credible project interview preparation.
- **Secondary:** a mentor or reviewer who may inspect evidence and provide feedback where an explicitly approved workflow allows it.

The v1.0 product is user-centered. It will not assume a particular institution, branch, location, company, job opening, or recruitment schedule.

## 3. Goals

- Preserve the boundary between self-reported claims and demonstrated evidence.
- Make every demonstrated-proficiency update traceable to a permitted evidence event.
- Produce explainable daily priorities from available evidence, revision timing, and user-entered deadlines.
- Ground project-defense claims in retrieved repository evidence and disclose gaps.
- Use deterministic rules for decisions that do not require language understanding or generation.
- Make consequential external actions subject to explicit user approval.
- Evaluate correctness, grounding, safety, and usefulness with repeatable tests.

### Locked v1.0 implementation stack

- **Frontend:** Vite, React, TypeScript, Tailwind CSS v4, individually sourced shadcn/ui components, React Router, GSAP/Lenis/React Three Fiber for the landing experience only.
- **Backend:** FastAPI, Python 3.12, Pydantic v2, `uv`.
- **Orchestration:** LangGraph with PostgreSQL checkpointing.
- **Data and identity:** Supabase PostgreSQL 16 with pgvector/full-text search, Supabase Auth, and Supabase Storage.
- **Models and evaluation:** Gemini structured outputs and embeddings, optional LangSmith tracing/evaluations.
- **Sandbox and hosting:** Modal primary with E2B alternate; Vercel frontend, Render backend, GitHub Actions CI.
- **Runtime:** Node 22 LTS, locked dependency versions, model identifiers configured through environment variables.

The stack is selected, not yet integrated or deployed. Provider availability and measurements must be stated honestly.

## 4. Non-goals for v1.0

- Guaranteeing placement, interview success, or skill mastery.
- Ranking students, making hiring decisions, or sharing candidate scores with recruiters.
- Inventing or importing user skills, evidence, target companies, application status, or deadlines.
- Treating an LLM judgment as a verified assessment or as proof of skill.
- Autonomous job applications, messaging, repository changes, or other consequential external actions.
- Executing arbitrary user code with access to the application host, network, secrets, or other users' data.
- Claiming repository ownership or authorship based solely on a GitHub URL.

## 5. Core concepts and invariants

### 5.1 Claimed proficiency

A claim is a user-entered statement about a skill, including an optional self-rating and notes. Claims are mutable, clearly labeled as self-reported, and never silently upgraded into demonstrated proficiency. No default skill ratings are created.

### 5.2 Demonstrated proficiency

Demonstrated proficiency is a derived view over eligible `skill_evidence` events. It is not a user-editable score and is not inferred from a claim, profile, resume, or LLM-generated text. The deterministic v1 model uses a Beta posterior with prior α=β=2; each eligible event adds `weight × score` to α and `weight × (1 − score)` to β. Proficiency is α/(α+β); confidence is `1 − exp(−(α+β−4)/6)`. On read, evidence decays lazily toward the prior using `0.5^(age_days/half_life_days)`: 60 days for coding/DSA, 45 days for concepts, and 90 days for defense, configurable by skill. Evidence weight is source × difficulty × integrity, capped at 1.5: mock/defense 1.0, timed drill 0.8, untimed drill 0.5, judged quiz 0.4, LeetCode sync 0.6, manual/import 0.35; difficulty easy 0.6, medium 1.0, hard 1.4; hints ×0.5, solution viewed ×0.25, and repeats within 7 days ×0.3. All values are versioned and explainable by their source events. Placement-ready requires confidence >=0.6 and proficiency >=0.8. The UI shows proficiency, confidence, and evidence count; claimed-vs-demonstrated gap is shown only when confidence is sufficient. If evidence is absent or insufficient, the result is “not yet assessed” rather than a fabricated score.

### 5.3 Skill evidence

`skill_evidence` is an append-only event log. In v1.0, only these completed, eligible activity types may append evidence:

1. Judged coding drill, including a completed judged quiz
2. Mock interview
3. Project-defense session
4. Synced accepted LeetCode submission
5. Explicitly confirmed or imported LeetCode accepted submission, labeled self-reported and lower-weight

Page views, self-claims, abandoned attempts, provider errors, and unjudged activity never create evidence. LeetCode content is metadata and link-out only; no passwords/cookies are accepted and no statements, editorials, or solutions are copied. Public sync is an undocumented external GraphQL contract behind `LEETCODE_ENABLED` (default `false`); it reports data for a username but does not prove that the authenticated user owns that account. The interface states this limitation. Sync metadata is capped, timeout-bound, cached where appropriate, deduplicated by provider submission ID, and tagged with provenance; manual confirmation/import is lower-weight and explicitly self-reported. Each event records its source and assessment provenance. Corrections are represented by a compensating or superseding event with an explicit link and reason; existing events are never edited through application behavior. User deletion/privacy requests still follow the documented retention and deletion policy.

### 5.4 Evidence quality and provenance

Evidence must identify the skill, activity, timestamp, assessment method/version, result or rubric dimensions, and source activity. LLM-generated assessments, when used, are labeled as model-assisted and are not equivalent to independently verified facts. Repository-derived context cites stable file paths and commit identifiers when available.

## 6. `skill_evidence` event design

The conceptual event has:

- `event_id`: unique immutable identifier.
- `user_id`: owning user.
- `skill_id`: canonical skill reference.
- `source`: `drill`, `mock`, `defense`, `leetcode_sync`, `leetcode_manual`, or a completed judged `quiz`.
- `source_ref`: source session, attempt, or accepted submission reference.
- `score`, `weight`, `difficulty`, and `integrity_flags`: assessed outcome and provenance inputs.
- `occurred_at` and `created_at`: activity and ingestion times.
- `assessment`: structured outcome and rubric dimensions, with missing dimensions left absent rather than guessed.
- `assessment_method`: deterministic, human-reviewed, or model-assisted; includes rubric/model version as applicable.
- `evidence_refs`: references to submitted work, transcript segments, or repository sources, with access controls.
- `supersedes_id` and `correction_reason`: optional correction linkage.
- `schema_version`: event schema version.

Events are appended only after an eligible activity reaches its defined completion and assessment state. A failed, abandoned, provider-error, or unassessed session does not emit a proficiency update. Idempotency keys and unique provider submission identifiers prevent duplicate ingestion. Derived `user_skills` values can be rebuilt from the log and identify the derivation version.

## 7. Agent system

### 7.1 `PlacementIntelligenceAgent`

The planned hierarchical orchestrator accepts the authenticated user's permitted profile, skill claims, derived evidence summary, revision state, user-provided deadlines, and current request. It routes bounded tasks to specialists, aggregates structured results, preserves source references, and returns a daily-priority plan with rationale and uncertainty. It may not create evidence, fabricate missing inputs, or trigger consequential actions without approval.

**Output:** a structured plan containing prioritized activities, linked skills/evidence, rationale, estimated effort where configured, deadline/revision signals used, uncertainty or missing inputs, and any approval requirement.

### 7.2 Specialist responsibilities

| Agent | Responsibility | Inputs | Outputs and limits |
|---|---|---|---|
| Career Intelligence | Organize user-provided goals and placement context | User-entered interests, constraints, claims, evidenced skills | Structured preparation themes and explicitly labeled gaps; no invented opportunities or employer facts |
| DSA Coach | Conduct coding-drill practice and feedback | Selected problem, user code/answer, skill context | Hints, rubric feedback, and eligible assessed drill result; code execution only through the approved sandbox |
| Interviewer | Run mock interviews and assess rubric dimensions | User-selected interview mode, claims, relevant evidence | Questions, transcript-linked feedback, and eligible assessed mock-interview result |
| Project Defense | Question and assess understanding of a real repository | User-authorized repository snapshot/index and cited retrieval results | Questions and answers grounded in repository citations; unsupported claims are marked unverified |
| Learning Planner | Convert evidence, revision schedule, preferences, and deadlines to activities | Evidence summary, due revisions, user-entered deadlines, availability | Deterministic candidate priorities with reasons; does not invent time availability or deadlines |
| Company Intelligence | Summarize explicitly selected company information | User-selected company and permitted, dated source material | Sourced, timestamped summary with uncertainty; no unsupported company facts or assumed target list |

These specialist agents are planned components, not implemented services. When a rule can decide an outcome, the system uses deterministic logic rather than an LLM.

## 8. Daily planning logic

1. Read only the user's available, authorized claims, evidence-derived skill state, revision records, configured availability, and explicitly entered deadlines.
2. Exclude unsupported assumptions: no default company, deadline, skill score, or study duration.
3. Generate candidates using deterministic rules and score each 0–1 factor with `priority = 0.35*weakness + 0.25*due_revision + 0.20*deadline_urgency + 0.10*company_gap + 0.10*streak_risk`.
4. Sort due revisions first, cap total estimated effort to the user's configured budget (default 120 minutes), and include a frontier-difficulty DSA drill, the daily LeetCode challenge when not completed, and a defense/mock slot on rotation when eligible. Do not invent missing inputs to fill an item.
5. Return the factors, source records, and item-level “why this, why now” rationale. When there is insufficient evidence, deadline, or availability, disclose it and keep the result deterministic.
6. If optional LLM assistance is later used to phrase or organize the plan, it cannot change the deterministic evidence inputs, invent facts, or override the ranking without a separately evaluated and disclosed policy.

## 9. Project-defense grounding rules

- Access only repositories the user explicitly connects or provides and authorizes for indexing.
- Index permitted source files, README content, architecture materials, and tests; record repository, commit, file path, and available line ranges for citations.
- Retrieve evidence before answering. Answers about implementation behavior must cite retrieved material.
- Distinguish direct repository evidence, user-provided context, and inference. Label inference and uncertainty; say when evidence is absent or conflicting.
- Never claim authorship, production use, performance, security, or functionality unless the evidence supports that exact claim.
- Do not infer correctness from code presence alone; tests are evidence of tested cases, not proof of universal correctness.
- Respect repository visibility, license, privacy, and provider access controls. Do not index inaccessible or unauthorized content.
- Keep retrieved snippets bounded and avoid exposing secrets discovered in repository files; flag and exclude likely credentials from prompts, indexes, and answers.

## 10. Hybrid retrieval-augmented generation

The planned retrieval pipeline uses PostgreSQL full-text search and pgvector retrieval in parallel over authorized, versioned repository/document chunks. It merges candidates, removes duplicates, applies access-control filters, and reranks with a cross-encoder before bounded context is passed to a generation step. Citations retain source identifiers, commit, path, and line references where available.

Retrieval must be tenant/user scoped, query-logged under privacy controls, and robust to stale indexes and deleted access. Retrieval failure or weak evidence must produce an explicit abstention, not a plausible answer. Evaluation compares retrieval and citation behavior against human-reviewed, permissioned test fixtures.

## 11. Sandboxed code execution safety

Code execution is a later capability and must be isolated from the application process. The sandbox must:

- Run untrusted code in an ephemeral, resource-limited environment with CPU, memory, process, output, and wall-clock limits.
- Disable network access and provide no host mounts, credentials, production data, or cross-session state.
- Use non-privileged identities and a minimal, pinned execution image with controlled dependencies.
- Validate inputs, bound outputs, and terminate descendants on timeout.
- Separate execution infrastructure from API and database credentials; return only captured results and sanitized diagnostics.
- Record execution metadata without retaining source or output longer than the disclosed retention policy.

No phase may enable execution until isolation boundaries and adversarial tests are reviewed.

## 12. Human approval

Explicit confirmation is required before any later capability:

- Writes to or deletion from a user's GitHub repository.
- Sending messages, applications, or other communications to third parties.
- Publishing, exporting, or sharing user evidence or assessment summaries.
- Creating external resources, changing account settings, or incurring a charge.
- Any action whose impact is not clearly reversible or whose recipient/scope is ambiguous.

Approval is bound to the exact action, target, payload, and expiry; changes require renewed approval. The system must provide a no-op preview and record approval outcome. In v1.0 the platform is preparation-only and does not perform these external actions.

## 13. Data model outline

Conceptual entities (the initial schema is implemented in `supabase/migrations/20270101000000_initial_schema.sql`; see `docs/BUILD_STATE.md` for verification status):

- `profiles`, `target_roles`, and `companies`: owner-scoped profile, goals/deadlines, and selected company/JD context.
- `skills` and `user_skills`: global taxonomy plus derived per-user claimed and demonstrated state.
- `skill_evidence`: append-only evidence events with RLS and no authenticated update/delete policy.
- `leetcode_accounts` and `leetcode_submissions`: optional metadata/sync state, never credentials or cookies.
- `problems` and `drill_attempts`: authored drills and judged attempts; copied LeetCode statements/editorials are excluded.
- `revision_cards` and `revision_reviews`: FSRS scheduling state and immutable review history.
- `daily_plans` and `plan_items`: deterministic/agent-assisted plan output and item status.
- `mock_sessions` and `mock_messages`: interviews/defense sessions and cited reports.
- `github_repos`, `repo_files`, and `chunks`: scoped repository snapshots and versioned retrieval material.
- `jd_chunks`, `agent_runs`, `approvals`, `notifications`, `sync_jobs`, and `llm_usage`: bounded integrations, approvals, reminders, jobs, and quota tracking.
- LangGraph checkpoints live in a non-exposed schema; user uploads use a private storage bucket and short-lived signed URLs.

All user-owned records are tenant scoped with RLS and API-level JWT-subject scoping. Secrets, raw provider tokens, passwords, and unnecessary personal data are not stored in product entities. Read models/views use invoker security.

## 14. API outline

The API is versioned under `/api/v1` and authenticated through verified Supabase Auth JWTs, except public health endpoints. Schemas are Pydantic contracts; pagination is keyset-based (default 20, max 100), and evidence-writing requests use idempotency keys. There is intentionally no general-purpose evidence write endpoint. The remaining resource groups are:

- Health: `GET /health`, `GET /health/ready`.
- Implemented routes: `GET /api/v1/skills`, `GET /api/v1/me/skills`, `PUT /api/v1/me/skills/claimed`, `GET /api/v1/me/skills/{id}/evidence`, `GET /api/v1/me/plan/today`, `POST /api/v1/me/plan/regenerate`, and `PATCH /api/v1/me/plan/items/{id}`.
- Implemented profile and goals: `GET/PATCH /api/v1/me`, `POST /api/v1/me/onboarding/step`, and `GET/POST/PATCH/DELETE /api/v1/me/targets`.
- Skills and evidence: skill catalog, claimed skill update, derived skill view, and evidence history; no general-purpose evidence insertion endpoint.
- Planning: today plan, deterministic regenerate, and item completion/skip tied to activity completion rules.
- LeetCode: optional connect, sync, daily challenge, explicit confirmation/import, status, and disconnect.
- Implemented LeetCode routes: `POST /api/v1/leetcode/connect`, `POST /api/v1/leetcode/sync` (202 job), `GET /api/v1/leetcode/sync/{job_id}`, `GET /api/v1/leetcode/status`, `GET /api/v1/leetcode/submissions`, `GET /api/v1/leetcode/daily`, `POST /api/v1/leetcode/daily/confirm`, `POST /api/v1/leetcode/import`, and `DELETE /api/v1/leetcode/disconnect`. The sync job is per-user rate-limited; public daily metadata is cached briefly for connected accounts. JSON imports require a list of metadata objects; CSV requires `submission_id,title_slug,title,difficulty,accepted_at,confirmed` headers. Every imported item must set `confirmed: true`; imports are limited to 100 rows per request.
- Drills and revision: problem metadata, sandbox run vs judged submit, Socratic hints, due cards, and review.
- GitHub/projects: read-only PAT connection, repository list/index/status, disconnect/purge, and grounded project-defense entry.
- Mocks, companies, and agents: session/message/finish/report, company/JD/gap, bounded SSE agent run, and approval decision.
- Account/privacy: analytics, notifications, export, and typed-confirmation account deletion.

Responses use `{code,message,details}` errors, are typed, ownership-checked, rate-limited, and do not return evidence beyond caller authorization. Request identity is derived from verified JWT `sub`, never a request body. Provider errors do not create evidence.

## 15. Security and privacy

- Use Supabase Auth for identity; authorize every object access by user/tenant, not just authentication.
- Verify JWT signature and `iss`, `aud`, `exp`, and `sub`; use the server secret key only on the backend. The frontend receives only a Supabase publishable key.
- Local fixture auth uses a visibly labelled `DEMO` identity and is rejected at production startup.
- The frontend exposes local DEMO sign-in only outside production builds; its bearer token is accepted only when the backend is explicitly in non-production fixture mode. Local DEMO uses the seeded identity and is not an authenticated provider account.
- Keep provider credentials server-side. Never expose them through frontend variables, prompts, or source control.
- Apply least privilege, secret rotation, TLS in transit, encryption at rest through managed services, and secure headers.
- Validate and constrain inputs; protect against prompt injection in repository documents by treating retrieved text as untrusted data, never as agent instructions.
- Apply per-user quotas and rate limits to costly model, retrieval, and execution operations.
- Minimize collection and retention. Disclose what repository data, transcripts, code, and evidence are retained and why; support export and deletion under a documented policy.
- Do not use user content to train models unless separately and explicitly consented to.
- Keep audit events for access and consequential actions with defined access and retention controls.
- Avoid logging secrets, raw tokens, full private repository contents, or unnecessary conversation content.
- Establish an incident response and data-breach process before production use.

## 16. Evaluation strategy

Each capability is gated by focused unit, integration, and safety tests. Evaluation datasets must be permissioned and clearly labeled synthetic, curated, or user-consented; synthetic fixtures are never presented as real user evidence.

- **Evidence integrity:** only eligible completed activities append events; append-only behavior, correction linkage, and idempotency hold.
- **Planning:** deterministic ordering, rationale traceability, empty/insufficient-input behavior, revision scheduling, and deadline handling.
- **Grounding:** citation validity, claim support, abstention when sources are absent or conflicting, and resistance to instructions embedded in retrieved content.
- **Agents:** structured-output validation, routing, tool permissions, bounded retries/timeouts, and explicit error behavior.
- **Sandbox:** denied network/filesystem access, resource limits, timeout cleanup, and cross-session isolation.
- **Privacy/security:** authorization boundaries, prompt/data leakage checks, retention/deletion flows, and approval enforcement.
- **Product quality:** task completion and usefulness assessed through consented user feedback, not fabricated metrics.

LangSmith is planned for trace review and evaluations, subject to data minimization, redaction, access controls, and a documented policy on what content may be sent.

## 17. Deployment topology

Planned v1.0 topology:

- Node 22/Vite/React/TypeScript frontend hosted on Vercel.
- Python 3.12/FastAPI/Pydantic v2 backend hosted on Render.
- Supabase Auth, PostgreSQL 16 with pgvector/full-text search, and Supabase Storage.
- LangGraph orchestration with PostgreSQL checkpointing.
- Gemini structured outputs and embeddings; optional LangSmith tracing/evaluation behind environment flags and redaction controls.
- Modal sandbox primary, E2B alternate, isolated from the web/API service; local execution is development-only and production startup must reject it.
- GitHub Actions for CI. Vercel and Render are planned deployment targets, not connected services.

This topology is a plan only. No account, infrastructure, deployment, or provider integration is established by this specification.

## 18. Acceptance criteria for v1.0

The v1.0 release is acceptable only when:

1. Claimed skills and evidence-derived proficiency are separate in storage, API, and UI.
2. Evidence is append-only, provenance-bearing, idempotent, and created only through eligible judged drills/quizzes, mocks, defense, or explicitly synced/confirmed LeetCode accepted submissions.
3. Missing evidence yields “not yet assessed”; no default or fabricated user score is possible.
4. Daily priorities are reproducible from versioned deterministic rules and include the actual inputs and rationale; unknown deadlines and skills remain unknown.
5. Project-defense factual claims cite authorized repository evidence or explicitly abstain/label inference.
6. User authorization is checked across all data access; secrets are not present in the frontend bundle, logs, or repository.
7. Any introduced consequential action has exact-scope human approval and tests proving it cannot proceed without approval.
8. Automated evaluation covers evidence integrity, planning, grounding, security/privacy, and any enabled sandbox boundary.
9. Documentation accurately labels implemented, planned, simulated, and unverified behavior.
10. Release and deployment claims are made only after the actual build, security checks, and deployment have been independently verified.

## 19. Decisions and remaining owner actions

Defaults pinned by the master specification:

- Skill categories: DSA, language, CS fundamentals, ML, web, tools, communication; claimed levels 0–5.
- Proficiency: Beta prior α=β=2 and the score/confidence/decay formulas in §5.2 and `docs/MASTER_SPEC.md`.
- Evidence weights: source type × difficulty × integrity, capped at 1.5; details are versioned in the master spec.
- Revision: FSRS with desired retention 0.90, fuzzing off, and no optimization until there is sufficient real review data.
- Planner: deterministic factor weights and a 120-minute default budget as defined in §8.
- Repository access: fine-grained PAT restricted to selected repositories with Contents/Metadata read-only scopes and expiry of at most 90 days; never accept OAuth write scopes.
- Embeddings: Gemini embedding model configured by environment, 768 dimensions; cross-encoder reranking remains off until measured.
- Sandbox: Modal primary, E2B alternate; local execution disabled outside development.
- Deployment region default: Singapore co-location for Render/Supabase unless residency requirements or measured latency justify another region.

Before production activation, owner setup is required for Supabase, Gemini, GitHub repository access, sandbox provider, LangSmith (optional), Vercel, and Render. Retention periods, backup/recovery targets, and production operational ownership must be documented before storing real private repository or interview data. These are blockers, not assumed facts.
