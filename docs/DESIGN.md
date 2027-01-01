# Sadhana Labs Visual Identity

**Status:** Phase 0 design direction. This is a visual and interaction specification, not an implemented or validated interface.

## Design concept: The Practice Loop

The signature visual is a 3D orbital/Mobius ring carrying evidence nodes. Its form represents an ongoing cycle of practice and review; it must explain the difference between claimed and demonstrated proficiency rather than serve as decoration.

- **Claimed skills:** hollow, translucent ghost nodes. They communicate a user assertion that has not yet been substantiated.
- **Demonstrated skills:** solid signal-green nodes. They communicate the presence of eligible, traceable evidence, not a guarantee of mastery.
- The two node types must remain distinguishable without relying on color alone. Labels, shape, and accessible text provide the same distinction.
- The ring and nodes are conceptual visual language. They must not imply actual user data, scores, evidence, or outcomes when none are available.

## Visual language

- **Palette:** dark charcoal, warm cream, and signal green. These are the core identity colors; use contrast-checked shades for text and controls.
- **Typography:** oversized, expressive editorial typography with kinetic type used to emphasize the narrative, never to obscure content.
- **Surfaces:** soft neobrutalist cues, crisp edges, and hard, deliberate shadows. Avoid excessive ornament.
- **Transitions:** seamless section transitions should feel continuous and connected, echoing the loop. Motion must preserve clear orientation and not delay access to content.
- **Voice:** evidence-first, direct, and specific. Never use simulated results, invented statistics, or success claims as if they were real.

## Scroll narrative

The landing page tells one connected story in this order:

1. **Claim** — a skill can be stated, but a claim is not evidence.
2. **Prove** — practice produces traceable demonstrations.
3. **Defend** — repository-grounded project understanding can be questioned.
4. **Plan** — evidence, revision needs, and supplied deadlines guide practice.
5. **Place** — preparation is directed toward the user's goals; no placement outcome is promised.

Transitions should visually carry the ring and its evidence nodes between sections. Each section must remain understandable without motion or WebGL.

## Landing page and product app

- **Landing page:** cinematic and 3D-interactive, using The Practice Loop to explain the product's evidence model and narrative.
- **Product app:** calmer and usability-first under the same palette, typography, and node semantics. Prioritize readable evidence, clear status, accessible controls, and efficient daily use over spectacle.
- The landing prototype is not a dashboard. Do not build the full dashboard until the prototype's performance and accessibility gate in `docs/ROADMAP.md` passes.

## Motion and interaction stack

Planned motion stack:

- React Three Fiber for the orbital/Mobius scene.
- GSAP ScrollTrigger for scroll-linked narrative transitions.
- Lenis for smooth scrolling where it improves the experience.

All motion is progressive enhancement. Semantic content and controls must render and work before the 3D scene or animation initializes. Motion may not block content, input, navigation, or assistive technology. Pause or simplify offscreen and non-essential animation.

### Accessibility and fallback requirements

- Respect `prefers-reduced-motion`; provide a genuinely static, complete narrative with no scroll-scrubbed or autoplay motion.
- If WebGL is unavailable, initialization fails, or the device is mobile/low capability, show a lightweight static illustration or semantic diagram of the two node states and the narrative.
- Keep all meaning available in normal document content, not only inside the canvas. Provide accessible names/descriptions for interactive controls and a non-canvas equivalent for the diagram.
- Support keyboard navigation and visible focus; do not make scroll hijacking necessary to use the page.
- Test contrast, zoom/reflow, touch targets, and screen-reader reading order.

## Performance budget and gate

These are planned acceptance budgets, not measured results. The landing gate must use the measurement conditions and full budget table in `docs/PERFORMANCE.md`.

- Mobile lab: Moto G Power profile, Slow 4G (1.6 Mbps, 150 ms RTT), 4x CPU slowdown; report median of three Lighthouse runs.
- Landing initial JavaScript: at most **220 KB Brotli** (180 KB target); lazy 3D chunk: at most **350 KB**.
- Core Web Vitals: **LCP <= 2.5 s** (2.0 s target), **INP <= 200 ms**, **CLS <= 0.1** (0.05 target), and **TBT <= 300 ms**.
- Maintain desktop median **>=55 fps** (p95 frame <=22 ms) and mobile median **>=30 fps** (p95 frame <=40 ms), dropping quality tiers when needed.
- Practice Loop: at most **25 draw calls** and **120,000 desktop / 60,000 mobile triangles**.
- Semantic headline, narrative, and primary navigation render without waiting for JavaScript, WebGL, fonts, or animation.
- Interactions and scrolling remain responsive while the 3D scene loads or runs; if any budget is missed, degrade to the static fallback rather than delaying content or input.

Passing these budgets does not by itself establish broad real-user Web Vitals; label lab measurements as lab measurements. Full conditions and other bundle/backend budgets are tracked in `docs/PERFORMANCE.md`. The dashboard must not start until this gate and the reduced-motion, mobile, and no-WebGL fallback checks pass.

## Inspiration boundaries

Use the following references for broad craft inspiration only:

- Scaler x Wispr “India Runs on Voice” for editorial design, soft neobrutalism, and interactive storytelling.
- lusion.co for 3D, motion, and interactive craft.

Do not copy layouts, assets, distinctive compositions, or branded elements. Build an original Sadhana Labs visual system centered on The Practice Loop.

## Explicitly avoid

- Generic AI-looking layouts.
- Repetitive card grids.
- Blue-purple gradients.
- Generic glassmorphism.
- Purposeless animation or motion that obstructs reading, input, or navigation.
- Fake stats, fabricated evidence, or visual states that imply real user performance without real evidence.
