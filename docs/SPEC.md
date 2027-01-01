# Sadhana Labs v1.0 Specification

**Status:** Phase 0 specification. This document describes intended behavior; it does not claim that any feature or integration is implemented or verified.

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

Demonstrated proficiency is a derived view over eligible `skill_evidence` events. It is not a user-editable score and is not inferred from a claim, profile, resume, or LLM-generated text. Its calculation is deterministic, versioned, and explainable in terms of its source events. If evidence is absent or insufficient, the result is “not yet assessed” rather than a fabricated score.

### 5.3 Skill evidence

`skill_evidence` is an append-only event log. In v1.0, only these completed activity types may append evidence:

1. Coding drill
2. Mock interview
3. Project-defense session

Each event records its source activity and assessment provenance. Corrections are represented by a compensating or superseding event with an explicit link and reason; existing events are never edited or deleted through application behavior. User deletion/privacy requests require a separately designed retention and deletion policy and must not be described as immutable storage overriding applicable rights.

### 5.4 Evidence quality and provenance

Evidence must identify the skill, activity, timestamp, assessment method/version, result or rubric dimensions, and source activity. LLM-generated assessments, when used, are labeled as model-assisted and are not equivalent to independently verified facts. Repository-derived context cites stable file paths and commit identifiers when available.

## 6. `skill_evidence` event design

The conceptual event has:

- `event_id`: unique immutable identifier.
- `user_id`: owning user.
- `skill_id`: canonical skill reference.
- `activity_type`: `coding_drill`, `mock_interview`, or `project_defense`.
- `activity_id`: source session or drill identifier.
- `occurred_at` and `recorded_at`: activity and ingestion times.
- `assessment`: structured outcome and rubric dimensions, with missing dimensions left absent rather than guessed.
- `assessment_method`: deterministic, human-reviewed, or model-assisted; includes rubric/model version as applicable.
- `evidence_refs`: references to submitted work, transcript segments, or repository sources, with access controls.
- `supersedes_event_id` and `correction_reason`: optional correction linkage.
- `schema_version`: event schema version.

Events are appended only after an eligible activity reaches its defined completion and assessment state. A failed, abandoned, or unassessed session does not emit a positive proficiency update. Idempotency keys prevent duplicate ingestion. Derived views can be rebuilt from the log and must identify the derivation version.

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
3. Generate candidates using deterministic rules: due spaced revisions, skills with evidence-backed needs for practice, and user-entered deadlines within the configured planning horizon.
4. Rank candidates using a documented, versioned priority function. It must expose the factors and inputs that affected ordering. The initial weights and planning horizon remain product decisions and must be fixed and tested before implementation.
5. Apply user constraints and return a plan with provenance, rationale, and “insufficient data” when appropriate. Do not fill empty plans with fabricated activities.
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

Conceptual entities (not implemented schema):

- `users`: identity-provider subject and minimal preferences.
- `skill_catalog`: versioned canonical skill identifiers and labels.
- `skill_claims`: mutable user statements, ratings if supplied, and update times.
- `skill_evidence`: append-only events as specified above.
- `activity_sessions`: coding drills, mock interviews, and project-defense sessions, with explicit state and ownership.
- `revision_items`: evidence-linked review items and due dates.
- `user_deadlines`: user-entered deadline, source, and optional associated goal.
- `repository_connections` and `repository_snapshots`: provider reference, granted scopes, commit, index status, and deletion state.
- `document_chunks`: access-scoped content, source metadata, text-search representation, and vector embedding.
- `agent_runs`: bounded orchestration state, input/output references, model/prompt versions, and errors.
- `approvals`: action preview, target, payload digest, user decision, and expiry.
- `audit_events`: security-sensitive access and action history with retention controls.

All user-owned records are tenant scoped. Secrets, raw provider tokens, and unnecessary personal data are not stored in these product entities.

## 14. API outline

The planned API is versioned under `/api/v1` and authenticated through Supabase Auth. Exact paths and schemas are implementation decisions, subject to these resource groups:

- `GET/PATCH /profile`: read and update allowed user preferences.
- `GET/POST /skill-claims`: list or manage self-reported claims.
- `GET /skills/evidence`: read authorized evidence history and derived summaries; no general-purpose evidence creation endpoint.
- `POST /activities/{type}` and `POST /activities/{id}/complete`: create/complete eligible practice sessions; evidence is emitted by validated completion workflows only.
- `GET/POST /planning/daily`: retrieve or request a daily plan and its rationale.
- `POST/DELETE /repositories`: connect or disconnect an authorized repository; operations require scoped provider authorization.
- `POST /project-defense/sessions`: start an authorized, repository-grounded session.
- `GET /approvals` and `POST /approvals/{id}/decision`: review and decide exact pending actions if such actions are introduced later.

Responses must be typed, ownership-checked, rate-limited where appropriate, and avoid returning evidence beyond the caller's authorization. Error responses must not reveal secrets or cross-tenant record existence.

## 15. Security and privacy

- Use Supabase Auth for identity; authorize every object access by user/tenant, not just authentication.
- Keep service-role keys and provider credentials server-side. Never expose them through frontend variables or source control.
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

- React/TypeScript frontend hosted on Vercel.
- FastAPI backend hosted on Render.
- Supabase Auth, PostgreSQL 16 with pgvector/full-text search, and Supabase Storage.
- LangGraph orchestration with PostgreSQL checkpointing.
- Gemini API for constrained structured generation and LangSmith for controlled tracing/evaluation.
- Isolated sandbox infrastructure, if approved and implemented in a later phase, separated from the web/API service.

This topology is a plan only. No account, infrastructure, deployment, or provider integration is established by this specification.

## 18. Acceptance criteria for v1.0

The v1.0 release is acceptable only when:

1. Claimed skills and evidence-derived proficiency are separate in storage, API, and UI.
2. Evidence is append-only, provenance-bearing, idempotent, and created only through the three permitted assessed activity types.
3. Missing evidence yields “not yet assessed”; no default or fabricated user score is possible.
4. Daily priorities are reproducible from versioned deterministic rules and include the actual inputs and rationale; unknown deadlines and skills remain unknown.
5. Project-defense factual claims cite authorized repository evidence or explicitly abstain/label inference.
6. User authorization is checked across all data access; secrets are not present in the frontend bundle, logs, or repository.
7. Any introduced consequential action has exact-scope human approval and tests proving it cannot proceed without approval.
8. Automated evaluation covers evidence integrity, planning, grounding, security/privacy, and any enabled sandbox boundary.
9. Documentation accurately labels implemented, planned, simulated, and unverified behavior.
10. Release and deployment claims are made only after the actual build, security checks, and deployment have been independently verified.

## 19. Open questions

These decisions must be settled before the relevant implementation phase; no value is assumed here.

1. Which canonical skill taxonomy and user-visible skill granularity should v1.0 use?
2. What rubric dimensions, confidence policy, and deterministic aggregation formula define demonstrated proficiency?
3. Which planning horizon, availability inputs, revision intervals, and priority weights should be used?
4. Which GitHub authorization scopes and repository file types are necessary, and what are the index/transcript retention and deletion periods?
5. What user consent and review policy is required for model-assisted assessment and LangSmith traces?
6. Which sandbox technology and operational isolation model meet the safety requirements?
7. Which cross-encoder and embedding models, if any, satisfy quality, privacy, cost, and latency constraints?
8. Which production regions, backup/recovery targets, monitoring controls, and operational owners are required?
