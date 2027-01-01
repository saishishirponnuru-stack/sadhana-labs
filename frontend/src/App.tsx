import { lazy, Suspense } from 'react'

const AuthRoutes = lazy(() => import('./AuthRoutes'))
const LandingPage = lazy(() =>
  import('./pages/LandingPage').then((module) => ({
    default: module.LandingPage,
  })),
)

export default function App() {
  if (window.location.pathname === '/') {
    return (
      <Suspense
        fallback={
          <main className="landing-loading" aria-busy="true">
            <p>Sadhana Labs</p>
          </main>
        }
      >
        <LandingPage />
      </Suspense>
    )
  }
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
