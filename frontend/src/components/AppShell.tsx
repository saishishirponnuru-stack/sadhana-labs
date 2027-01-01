import { Link, NavLink, Outlet, useNavigate } from 'react-router-dom'
import { useState } from 'react'
import { useAuth } from '../auth/useAuth'

export function AppShell() {
  const { isDemo, signOut } = useAuth()
  const navigate = useNavigate()
  const [error, setError] = useState('')

  async function handleSignOut() {
    setError('')
    try {
      await signOut()
      navigate('/login', { replace: true })
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : 'Sign out could not be completed.')
    }
  }

  return (
    <div className="min-h-svh">
      <header className="border-b border-cream/15">
        <div className="mx-auto flex min-h-16 w-full max-w-6xl items-center justify-between gap-4 px-5 sm:px-8">
          <Link className="font-display text-xl font-semibold text-cream" to="/app">
            Sadhana Labs
          </Link>
          <nav aria-label="Main navigation" className="flex flex-wrap items-center justify-end gap-3">
            <NavLink
              className={({ isActive }) =>
                `text-sm ${isActive ? 'text-signal' : 'text-cream/70'}`
              }
              end
              to="/app"
            >
              Practice
            </NavLink>
            <NavLink
              className={({ isActive }) =>
                `text-sm ${isActive ? 'text-signal' : 'text-cream/70'}`
              }
              to="/app/dsa"
            >
              DSA drills
            </NavLink>
            <NavLink
              className={({ isActive }) =>
                `text-sm ${isActive ? 'text-signal' : 'text-cream/70'}`
              }
              to="/app/revision"
            >
              Revision
            </NavLink>
            <NavLink
              className={({ isActive }) =>
                `text-sm ${isActive ? 'text-signal' : 'text-cream/70'}`
              }
              to="/app/leetcode"
            >
              LeetCode
            </NavLink>
            <NavLink
              className={({ isActive }) =>
                `text-sm ${isActive ? 'text-signal' : 'text-cream/70'}`
              }
              to="/app/projects"
            >
              Projects
            </NavLink>
            <NavLink
              className={({ isActive }) =>
                `text-sm ${isActive ? 'text-signal' : 'text-cream/70'}`
              }
              to="/app/agent"
            >
              Agent
            </NavLink>
            <NavLink
              className={({ isActive }) =>
                `text-sm ${isActive ? 'text-signal' : 'text-cream/70'}`
              }
              to="/app/settings"
            >
              Settings
            </NavLink>
            {isDemo && (
              <span className="border border-signal/60 px-2 py-1 font-mono text-[0.65rem] uppercase tracking-widest text-signal">
                DEMO
              </span>
            )}
            <button
              className="min-h-10 border border-cream/25 px-3 text-sm text-cream hover:border-signal focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-signal"
              onClick={() => void handleSignOut()}
              type="button"
            >
              Sign out
            </button>
          </nav>
        </div>
      </header>
      {error && (
        <p className="mx-auto mt-4 max-w-6xl px-5 text-sm text-red-200" role="alert">
          {error}
        </p>
      )}
      <Outlet />
    </div>
  )
}
