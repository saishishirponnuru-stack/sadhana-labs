import { lazy, Suspense } from 'react'

const AuthRoutes = lazy(() => import('./AuthRoutes'))

function LandingPage() {
  return (
    <main className="mx-auto grid min-h-svh w-full max-w-7xl grid-cols-1 items-center gap-12 px-6 py-16 md:grid-cols-[1.05fr_0.95fr] md:px-12">
      <section className="max-w-3xl">
        <p className="mb-6 font-mono text-sm uppercase tracking-[0.18em] text-signal">
          Sadhana Labs · Practice with evidence
        </p>
        <h1 className="font-display text-5xl font-semibold leading-[0.98] tracking-[-0.06em] text-cream sm:text-7xl">
          Practice that
          <br />
          <span className="text-signal">proves itself.</span>
        </h1>
        <p className="mt-7 max-w-xl text-lg leading-relaxed text-cream/75">
          Keep what you claim distinct from what you demonstrate. Set your
          practice goals and see the evidence behind every measured skill.
        </p>
        <a
          className="mt-9 inline-flex min-h-12 items-center justify-center border-2 border-signal bg-signal px-5 py-3 font-semibold text-charcoal shadow-[5px_5px_0_0_#f3efdf] transition-transform hover:translate-x-0.5 hover:translate-y-0.5 hover:shadow-[3px_3px_0_0_#f3efdf] focus-visible:outline-2 focus-visible:outline-offset-4 focus-visible:outline-signal"
          href="/login"
        >
          Sign in or try local demo
        </a>
        <p className="mt-6 max-w-xl text-sm leading-relaxed text-cream/55">
          The placement practice dashboard is in progress. No placement
          outcomes, activity history, or performance results are implied.
        </p>
      </section>

      <figure className="mx-auto w-full max-w-[36rem]">
        <img
          alt="Conceptual practice loop: hollow claimed-skill nodes and solid evidence nodes"
          className="h-auto w-full"
          height="520"
          src="/poster.svg"
          width="800"
        />
        <figcaption className="mt-4 text-center text-sm text-cream/60">
          Concept illustration only — not user activity or measured results.
        </figcaption>
      </figure>
    </main>
  )
}

export default function App() {
  if (window.location.pathname === '/') return <LandingPage />
  return (
    <Suspense
      fallback={
        <main className="grid min-h-svh place-items-center" aria-busy="true">
          <p className="font-mono text-sm text-cream/70">Loading your practice space…</p>
        </main>
      }
    >
      <AuthRoutes />
    </Suspense>
  )
}
