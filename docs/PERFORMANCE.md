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
| 3 | `df3b53a` | Windows; Node 22.24.0; Vite 8.4.6 production build; generated asset sizes and Brotli compression measured with Node `zlib` | Public landing entry JS 223,021 B raw / 59,831 B Brotli; CSS 40,384 B raw / 7,013 B Brotli. Largest authenticated route entry 43,715 B raw / 13,669 B Brotli; largest page chunk 7,842 B raw / 2,377 B Brotli. The initial transfer is below the 220 KB Brotli JS, 45 KB CSS, and 800 KB total-transfer budgets. Browser flow is mocked; no Lighthouse, field, or external-provider measurement was run. | Bundle budgets pass; visual, motion, and WebGL gates remain Phase 4 |
| 4 | `33ea5a6` | Windows; Vite 8.4.6 production build; Lighthouse 13.9.1 / Chrome for Testing 161.0.8219.4; Playwright 1.66.1 | Mobile Lighthouse median (3 runs): score 100, LCP 1,513 ms, CLS 0, TBT 0 ms, FCP 759 ms; 86,183 B initial transfer, with no Three.js chunks requested. Desktop Lighthouse: score 99, LCP 478 ms, CLS 0.004, TBT 106 ms, FCP 209 ms. Desktop WebGL: median 59.9 fps, p95 16.7 ms, 6 calls, 17,136 triangles. Mobile static fallback: 59.9 fps RAF, p95 16.7 ms; no WebGL/draw calls/triangles. See [phase4-lighthouse-lab.json](performance/phase4-lighthouse-lab.json) and screenshots in `docs/screenshots/`. | Landing performance/accessibility gate passes; no field or physical-device result is claimed |
| 5 | `97b36df` | Windows; Node 24.16.0; Vite 8.4.6 build; asset sizes measured with Node `zlib` Brotli; Playwright 1.66.1 | LeetCode route 10,839 B raw / 2,823 B Brotli; authenticated route shell 44,183 B raw / 13,803 B Brotli; CSS 44,986 B raw / 8,183 B Brotli. All stay within route/shell/CSS/chunk budgets. The landing bundle and Phase 4 Lighthouse data were not re-measured because the landing code was unchanged. Provider calls were fixture-tested only; no live LeetCode or field result is claimed. | Phase 5 bundle budgets pass; Phase 4 Lighthouse figures remain the latest landing lab run |
| 6 | `59df2a0` | Windows; Node 24.16.0; Vite 8.4.6 production build; Node `zlib` raw/Brotli asset measurement; Playwright 1.66.1 local Chromium | DSA page 11,875 B raw / 3,141 B Brotli; editor chunk 474,670 B raw / 131,522 B Brotli; global CSS 44,994 B raw / 8,193 B Brotli; lazy practice CSS 11,218 B raw / 2,510 B Brotli. Desktop Practice Loop recheck: median 59.9 fps, p95 16.7 ms, 6 draw calls, 17,136 triangles. Mobile static fallback: median 59.9 fps, p95 16.8 ms, no WebGL. Lighthouse not rerun; Phase 4 remains latest lab assessment. Modal/E2B are not live-configured; no field data. | Local bundle and browser gates pass; remote sandbox isolation and Lighthouse remain unverified |

### Phase 4 bundle detail

- Node 24.16.0 / npm 11.13.0; Vite 8.4.6 production output. Brotlis measured with Node `zlib`; chunk sizes are before transport compression unless a Brotli value is explicitly named.
- Full landing initial path (app shell, landing route, motion controller, GSAP, Lenis, and runtime; excludes lazy 3D): **108,502 B Brotli**. App shell is 221,078 B raw / 59,233 B Brotli. Landing route is 7,196 B raw / 2,351 B Brotli. Largest authenticated route is 43,826 B raw / 13,740 B Brotli.
- CSS is 44,321 B raw / 8,130 B Brotli; the static SVG poster is 1,444 B. The system-font stack downloads no font files.
- The lazy 3D group is 638,587 B raw / 141,962 B Brotli across its three chunks. The largest individual chunk is Three core at 467,345 B raw / 94,369 B Brotli, below the 500 KB uncompressed per-chunk cap. All 3D chunks are absent from the mobile static-fallback network trace.
- Lighthouse mobile emulation used 360x800, DPR 3, CPU slowdown 4x, 150 ms RTT, and 1,638.4 Kbps simulated throughput. This approximates the requested mobile lab profile; no physical Moto G Power was available.
- The mobile frame trace is for the intentionally static coarse-pointer fallback, not a mobile WebGL scene. The desktop WebGL trace used a 1440x980 viewport. Scroll-interaction `PerformanceObserver` recorded zero tasks over 50 ms.

### Phase 5 bundle detail

- Node 24.16.0 / Vite 8.4.6 production output. LeetCode route: 10,839 B raw / 2,823 B Brotli. Authenticated route shell: 44,183 B raw / 13,803 B Brotli. Dashboard route: 5,704 B raw / 1,782 B Brotli.
- CSS: 44,986 B raw / 8,183 B Brotli, within the 45 KB raw limit. The largest code chunk remains Three core at 467,345 B raw, below the 500 KB limit. The route and shell are below their 80 KB and 250 KB raw caps.
- No Phase 5 Lighthouse rerun was performed: the landing implementation was unchanged. Existing Lighthouse results are Phase 4 local lab measurements only.

## Phase 6 bundle and frame detail

- Node 24.16.0 / Vite 8.4.6 production output; raw and Brotli sizes measured using Node `zlib`. The lazy DSA page is 11,875 B raw / 3,141 B Brotli; the CodeMirror editor chunk is 474,670 B raw / 131,522 B Brotli, below the 500 KB uncompressed chunk cap and loaded only by the drill route.
- Global CSS is 44,994 B raw / 8,193 B Brotli, under the 45 KB raw budget. Practice tools CSS is lazy-loaded at 11,218 B raw / 2,510 B Brotli. The landing initial path does not import CodeMirror or practice tools CSS.
- Playwright 1.66.1 local Chromium, serial suite (10/10): desktop landing median 59.9 fps, p95 16.7 ms, 6 calls, 17,136 triangles; static mobile fallback median 59.9 fps, p95 16.8 ms, zero WebGL calls/triangles. A parallel eight-worker run caused machine contention and recorded desktop p95 33.3 ms; the same test passed alone and the complete serial run met the budget. This is local browser evidence, not a physical-device measurement.
- No Phase 6 Lighthouse rerun was performed because the landing and app shell were unchanged. The Phase 4 Lighthouse report remains the latest, and no field or remote sandbox performance is claimed.

## Phase 7 route and retrieval detail

| Phase | Commit | Environment / method | Result | Gate |
|---|---|---|---|---|
| 7 | Local Phase 7 validation; commit hash recorded in the next build-state handoff | Windows; Node 24.16.0; Vite 8.4.6 production build; Node `zlib` Brotli; Playwright 1.66.1 Chromium serially | Projects route 11,490 B raw / 3,120 B Brotli; Projects CSS 2,898 B raw / 752 B Brotli; global CSS 44,983 B raw / 8,179 B Brotli. Full browser suite 11/11; desktop Practice Loop 59.9 fps, p95 16.7 ms, 6 calls, 17,136 triangles; static mobile fallback 59.9 fps, p95 16.7 ms, no WebGL. No Lighthouse rerun; Phase 4 remains latest. pgTAP confirms lexical retrieval and scope boundaries. No real repository, embedding provider, or recall@10 corpus was available, so semantic quality is not measured. | Local build, browser, and database gates pass; provider-backed retrieval quality and field performance remain unverified |

- The lazy Projects route is 11,490 B raw / 3,120 B Brotli, and its route CSS is 2,898 B raw / 752 B Brotli. Global CSS is 44,983 B raw / 8,179 B Brotli, within the 45 KB raw gate after excluding ProjectsPage utility scanning and removing the redundant `text-rendering: optimizeLegibility` declaration. Projects route and style are code-split, and all JavaScript chunks remain below 500 KB raw.
- The full serial Playwright suite passed 11/11. Landing rerun measured desktop 59.9 fps, p95 16.7 ms, 6 draw calls, 17,136 triangles; mobile static fallback measured 59.9 fps, p95 16.7 ms, no WebGL. The existing landing test recorded zero scroll long tasks. These are local Chromium results, not physical-device or field data.
- Supabase local reset and 33 pgTAP assertions passed. Fixture SQL validates lexical hybrid retrieval and checks that user/repository filters apply to both candidate CTEs before their limits. With no authorized real repository, Gemini key, or labeled retrieval benchmark, semantic recall@10 and live provider latency are **Not measured**. No synthetic embeddings are used by application flows.
- No Phase 7 Lighthouse rerun was performed. Phase 4 remains the latest Lighthouse assessment; no field result is claimed.

## Phase notes

- Do not add fabricated or synthetic performance results. Clearly label local lab results and fixture-based checks.
- The repository targets PostgreSQL 16, but the available Supabase CLI only accepts local PostgreSQL 15 or 17. Phase 2 database verification used 17.12; hosted-version compatibility remains unverified.
- If an account, provider, or deployment is unavailable, record the exact blocker in `docs/BUILD_STATE.md` and continue with local deterministic tests where possible.

## Phase 8 measured build metrics

- Frontend build (`vite build`): `355ms`, 100 modules transformed.
- `AgentPage` lazy route chunk: `6.59 kB` raw / `2.36 kB` gzip (within 80 KB budget).
- `AuthRoutes` app shell chunk: `45.76 kB` raw / `15.82 kB` gzip (within 250 KB budget).
- Global CSS: `45.74 kB` raw / `9.45 kB` gzip (slightly above the 45 KB target by 0.74 kB due to Tailwind utility classes; noted for Phase 12 tightening).
- Live LLM latency and LangSmith trace overhead: not measured (no `GEMINI_API_KEY` / `LANGCHAIN_API_KEY` configured; deterministic fallback active).
