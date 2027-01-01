import { useEffect, useState } from 'react'
import { Link, Navigate } from 'react-router-dom'
import { getSupabaseClient, isSupabaseConfigured } from '../lib/supabase'
import { useAuth } from '../auth/useAuth'

export function AuthCallbackPage() {
  const { user } = useAuth()
  const code = new URLSearchParams(window.location.search).get('code')
  const callbackError = !isSupabaseConfigured
    ? 'Supabase Auth is not configured.'
    : !code
      ? 'This sign-in callback is incomplete. Please try signing in again.'
      : ''
  const [error, setError] = useState(callbackError)
  const [complete, setComplete] = useState(false)

  useEffect(() => {
    if (!isSupabaseConfigured || !code) return
    let active = true
    void getSupabaseClient()
      .then((client) => {
        if (!client) throw new Error('Supabase Auth is not configured.')
        return client.auth.exchangeCodeForSession(code)
      })
      .then(({ error: exchangeError }) => {
        if (!active) return
        if (exchangeError) setError(exchangeError.message)
        else setComplete(true)
      })
      .catch((reason: unknown) => {
        if (!active) return
        setError(reason instanceof Error ? reason.message : 'Sign-in could not be completed.')
      })
    return () => {
      active = false
    }
  }, [code])

  if (user && complete) return <Navigate replace to="/app" />

  return (
    <main className="grid min-h-svh place-items-center px-6">
      <section aria-busy={!error} className="max-w-lg text-center">
        <p className="font-mono text-xs uppercase tracking-widest text-signal">
          Account access
        </p>
        <h1 className="mt-3 font-display text-3xl font-semibold text-cream">
          {error ? 'Sign-in needs another try' : 'Completing sign-in…'}
        </h1>
        {error && (
          <>
            <p className="mt-4 text-sm text-red-300" role="alert">
              {error}
            </p>
            <Link className="mt-5 inline-block text-signal underline" to="/login">
              Return to sign in
            </Link>
          </>
        )}
      </section>
    </main>
  )
}
