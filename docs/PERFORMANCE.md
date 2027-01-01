# Performance Budgets and Measurements

## Measurement protocol

- **Mobile lab:** Lighthouse on Moto G Power profile, Slow 4G (1.6 Mbps, 150 ms RTT), 4× CPU slowdown; report the median of three runs.
- **Desktop lab:** record the Lighthouse desktop preset and browser version.
- **Field:** report p75 Web Vitals only when real-user measurements exist. Do not substitute lab scores.
- Record environment, commit, command/tool version, raw result location, and measured value in the phase table. A missing measurement is `Not measured`, never a presumed pass.
- Report warm backend results separately from cold/free-tier spin-up; do not average them together.

## Frontend budgets

| Metric | Gate | Target |
|---|---:|---:|
| LCP | <= 2.5 s | 2.0 s |
| CLS | <= 0.1 | 0.05 |
| INP | <= 200 ms | — |
| TBT | <= 300 ms | — |
| TTFB | <= 800 ms | — |
| Lighthouse mobile | >= 85 | 90 |
| Landing initial JavaScript | <= 220 KB Brotli | 180 KB |
| CSS | <= 45 KB | — |
| Fonts | <= 80 KB, at most 2 preloads | — |
| Hero image | <= 150 KB | — |
| Total initial transfer excluding lazy 3D | <= 800 KB | — |
| Lazy 3D chunk | <= 350 KB | — |
| App shell JavaScript | <= 250 KB | — |
| Route chunk | <= 80 KB | — |
| Any chunk, uncompressed | <= 500 KB | — |
| Long tasks during scroll/interaction | none > 50 ms | — |

Routes and 3D are code-split. The 3D scene is lazy, the poster is available first, and the canvas is never the LCP element.

## WebGL budgets

- Desktop: median >= 55 fps and p95 frame time <= 22 ms.
- Mobile: median >= 30 fps and p95 frame time <= 40 ms; drop quality tier when exceeded.
- Practice Loop draw calls <= 25; triangles <= 120,000 desktop / 60,000 mobile.
- Cap DPR by quality tier, pause offscreen and hidden-tab work, and dispose GPU resources on unmount.
- Reduced-motion, coarse-pointer, save-data, and WebGL failure use a complete static equivalent.

## Backend budgets

Warm p95 targets: health < 50 ms; CRUD < 200 ms; list/search < 300 ms; pgvector < 50 ms; RAG retrieval < 600 ms; SSE first event < 300 ms. LLM TTFT < 3 s is report-only. Sandbox hard limits are specified in `docs/MASTER_SPEC.md`.

The 512 MB backend target is RSS < 400 MB with one Uvicorn worker. Hot-path queries must be indexed, keyset-paginated, and explainable; a sequential scan above 10,000 rows on a hot path fails the gate.

## Phase results

| Phase | Commit | Environment / method | Result | Gate |
|---|---|---|---|---|
| 0 | `3a998b8529f3777140abdb56b7d53724f8de9168` | Documentation-only foundation | Not applicable | N/A |
| 1 | `ee849a61e6a61d6dfaa5b1d8a198aadf9de94557` | Windows; Node 22.24.0; Vite 8.4.6 production build; Brotli measured with Node `zlib` | Initial JS 259,984 B raw / 70,664 B Brotli; CSS 34,554 B raw / 6,137 B Brotli; generated HTML 660 B raw. Brotli JS/CSS are below their initial transfer budgets. No Lighthouse, Moto G/Slow 4G, FPS, or field measurement run. | Bundle baseline recorded; runtime performance remains unverified |
| 2 | `76e248d` | Local Supabase CLI 3.8.0, PostgreSQL 17.12; `EXPLAIN (ANALYZE, BUFFERS)` on evidence, due-revision, and FTS queries | Evidence query used `skill_evidence_user_skill_time_idx` (0.093 ms); due-revision query used `revision_cards_user_due_idx` (0.039 ms); chunk query used `chunks_user_source_idx` (0.070 ms). All three tables had zero user rows in the clean DEMO seed; the FTS GIN index was not selected on the empty chunk table. These are local plan checks, not representative throughput or production measurements. | Reset and 16 pgTAP checks pass; query paths are indexed, real-data selectivity remains unverified |
| 3 | Pending commit | Windows; Node 22.24.0; Vite 8.4.6 production build; generated asset sizes and Brotli compression measured with Node `zlib` | Public landing entry JS 223,021 B raw / 59,831 B Brotli; CSS 40,384 B raw / 7,013 B Brotli. Largest authenticated route entry 43,715 B raw / 13,669 B Brotli; largest page chunk 7,842 B raw / 2,377 B Brotli. The initial transfer is below the 220 KB Brotli JS, 45 KB CSS, and 800 KB total-transfer budgets. Browser flow is mocked; no Lighthouse, field, or external-provider measurement was run. | Bundle budgets pass; visual, motion, and WebGL gates remain Phase 4 |

## Phase notes

- Do not add fabricated or synthetic performance results. Clearly label local lab results and fixture-based checks.
- The repository targets PostgreSQL 16, but the available Supabase CLI only accepts local PostgreSQL 15 or 17. Phase 2 database verification used 17.12; hosted-version compatibility remains unverified.
- If an account, provider, or deployment is unavailable, record the exact blocker in `docs/BUILD_STATE.md` and continue with local deterministic tests where possible.
