import { lazy, Suspense } from 'react'
import { BrowserRouter, Navigate, Route, Routes } from 'react-router-dom'
import { AuthProvider } from './auth/AuthProvider'
import { ProtectedRoute } from './auth/ProtectedRoute'
import { AppShell } from './components/AppShell'

const AgentPage = lazy(() =>
  import('./pages/AgentPage').then((module) => ({
    default: module.AgentPage,
  })),
)
const AuthCallbackPage = lazy(() =>
  import('./pages/AuthCallbackPage').then((module) => ({
    default: module.AuthCallbackPage,
  })),
)
const DashboardPage = lazy(() =>
  import('./pages/DashboardPage').then((module) => ({
    default: module.DashboardPage,
  })),
)
const DrillsPage = lazy(() =>
  import('./pages/DrillsPage').then((module) => ({
    default: module.DrillsPage,
  })),
)
const LoginPage = lazy(() =>
  import('./pages/LoginPage').then((module) => ({ default: module.LoginPage })),
)
const LeetCodePage = lazy(() =>
  import('./pages/LeetCodePage').then((module) => ({
    default: module.LeetCodePage,
  })),
)
const OnboardingPage = lazy(() =>
  import('./pages/OnboardingPage').then((module) => ({
    default: module.OnboardingPage,
  })),
)
const ProjectsPage = lazy(() =>
  import('./pages/ProjectsPage').then((module) => ({
    default: module.ProjectsPage,
  })),
)
const RevisionPage = lazy(() =>
  import('./pages/RevisionPage').then((module) => ({
    default: module.RevisionPage,
  })),
)
const SettingsPage = lazy(() =>
  import('./pages/SettingsPage').then((module) => ({
    default: module.SettingsPage,
  })),
)

function NotFound() {
  return (
    <main className="grid min-h-svh place-items-center px-6 text-center">
      <section>
        <p className="font-mono text-sm uppercase tracking-widest text-signal">
          404 · Not found
        </p>
        <h1 className="mt-4 font-display text-4xl font-semibold text-cream">
          This page is not part of the current build.
        </h1>
        <a className="mt-6 inline-block text-signal underline" href="/">
          Return to overview
        </a>
      </section>
    </main>
  )
}

export default function AuthRoutes() {
  return (
    <BrowserRouter>
      <AuthProvider>
        <Suspense
          fallback={
            <main className="grid min-h-svh place-items-center" aria-busy="true">
              <p className="font-mono text-sm text-cream/70">Loading…</p>
            </main>
          }
        >
          <Routes>
            <Route element={<Navigate replace to="/login" />} path="/" />
            <Route element={<LoginPage />} path="/login" />
            <Route element={<AuthCallbackPage />} path="/auth/callback" />
            <Route
              element={
                <ProtectedRoute>
                  <OnboardingPage />
                </ProtectedRoute>
              }
              path="/onboarding"
            />
            <Route
              element={
                <ProtectedRoute>
                  <AppShell />
                </ProtectedRoute>
              }
            >
              <Route element={<DashboardPage />} path="/app" />
              <Route element={<DrillsPage />} path="/app/dsa" />
              <Route element={<DrillsPage />} path="/app/dsa/:slug" />
              <Route element={<RevisionPage />} path="/app/revision" />
              <Route element={<LeetCodePage />} path="/app/leetcode" />
              <Route element={<ProjectsPage />} path="/app/projects" />
              <Route element={<AgentPage />} path="/app/agent" />
              <Route element={<SettingsPage />} path="/app/settings" />
            </Route>
            <Route element={<Navigate replace to="/app" />} path="/app/*" />
            <Route element={<NotFound />} path="*" />
          </Routes>
        </Suspense>
      </AuthProvider>
    </BrowserRouter>
  )
}
