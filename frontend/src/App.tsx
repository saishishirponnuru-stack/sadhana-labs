import { BrowserRouter, Link, Route, Routes } from 'react-router-dom'

function FoundationLanding() {
  return (
    <main className="mx-auto grid min-h-svh w-full max-w-7xl grid-cols-1 items-center gap-12 px-6 py-16 md:grid-cols-[1.05fr_0.95fr] md:px-12">
      <section className="max-w-3xl">
        <p className="mb-6 font-mono text-sm uppercase tracking-[0.18em] text-signal">
          Sadhana Labs · Phase 1 foundation
        </p>
        <h1 className="font-display text-5xl font-semibold leading-[0.98] tracking-[-0.06em] text-cream sm:text-7xl">
          Practice that
          <br />
          <span className="text-signal">proves itself.</span>
        </h1>
        <p className="mt-7 max-w-xl text-lg leading-relaxed text-cream/75">
          Claims and demonstrated skills are kept distinct. The evidence engine
          and daily priorities are planned next; this foundation has no user
          data or working placement features yet.
        </p>
        <Link
          className="mt-9 inline-flex min-h-12 items-center justify-center border-2 border-signal bg-signal px-5 py-3 font-semibold text-charcoal shadow-[5px_5px_0_0_#f3efdf] transition-transform hover:translate-x-0.5 hover:translate-y-0.5 hover:shadow-[3px_3px_0_0_#f3efdf] focus-visible:outline-2 focus-visible:outline-offset-4 focus-visible:outline-signal"
          to="/app"
        >
          View app foundation
        </Link>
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

function AppFoundation() {
  return (
    <main className="mx-auto flex min-h-svh w-full max-w-5xl flex-col px-6 py-8 md:px-12">
      <header className="flex items-center justify-between border-b border-cream/15 pb-5">
        <Link className="font-display text-xl font-semibold text-cream" to="/">
          Sadhana Labs
        </Link>
        <span className="font-mono text-xs uppercase tracking-widest text-signal">
          Foundation
        </span>
      </header>
      <section className="my-auto py-16" aria-labelledby="app-heading">
        <p className="font-mono text-sm uppercase tracking-[0.18em] text-signal">
          No account connected
        </p>
        <h1
          className="mt-4 font-display text-4xl font-semibold tracking-tight text-cream sm:text-6xl"
          id="app-heading"
        >
          Your practice space is not built yet.
        </h1>
        <p className="mt-6 max-w-2xl text-lg leading-relaxed text-cream/70">
          No profile, skills, evidence, streaks, or plans have been loaded.
          Phase 2 will implement the evidence ledger and deterministic daily
          priorities before this app shell is expanded.
        </p>
        <Link
          className="mt-8 inline-flex min-h-11 items-center border border-cream/30 px-4 py-2 text-cream transition-colors hover:border-signal hover:text-signal focus-visible:outline-2 focus-visible:outline-offset-4 focus-visible:outline-signal"
          to="/"
        >
          Back to overview
        </Link>
      </section>
    </main>
  )
}

function NotFound() {
  return (
    <main className="grid min-h-svh place-items-center px-6 text-center">
      <section>
        <p className="font-mono text-sm uppercase tracking-widest text-signal">
          404 · Not found
        </p>
        <h1 className="mt-4 font-display text-4xl font-semibold text-cream">
          This page is not part of the foundation yet.
        </h1>
        <Link className="mt-6 inline-block text-signal underline" to="/">
          Return to overview
        </Link>
      </section>
    </main>
  )
}

export default function App() {
  return (
    <BrowserRouter>
      <Routes>
        <Route element={<FoundationLanding />} path="/" />
        <Route element={<AppFoundation />} path="/app" />
        <Route element={<NotFound />} path="*" />
      </Routes>
    </BrowserRouter>
  )
}
