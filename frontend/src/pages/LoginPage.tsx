import { useState, type FormEvent } from 'react'
import { Navigate, useLocation, useNavigate } from 'react-router-dom'
import { useAuth } from '../auth/useAuth'

export function LoginPage() {
  const {
    authEnabled,
    authError,
    isDemo,
    isLoading,
    signInWithEmail,
    signInWithProvider,
    startDemo,
    user,
  } = useAuth()
  const [email, setEmail] = useState('')
  const [message, setMessage] = useState('')
  const [error, setError] = useState('')
  const [pending, setPending] = useState(false)
  const navigate = useNavigate()
  const location = useLocation()
  const destination =
    (location.state as { from?: { pathname?: string } } | null)?.from?.pathname ??
    '/app'

  if (!isLoading && user) {
    return <Navigate replace to={isDemo ? '/onboarding' : destination} />
  }

  async function handleEmailSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    setPending(true)
    setError('')
    setMessage('')
    try {
      await signInWithEmail(email.trim())
      setMessage('Check your email for a sign-in link.')
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : 'Sign-in failed.')
    } finally {
      setPending(false)
    }
  }

  async function handleProvider(provider: 'google' | 'github') {
    setPending(true)
    setError('')
    try {
      await signInWithProvider(provider)
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : 'Sign-in failed.')
      setPending(false)
    }
  }

  function handleDemo() {
    startDemo()
    navigate('/onboarding', { replace: true })
  }

  return (
    <main className="mx-auto flex min-h-svh w-full max-w-xl flex-col justify-center px-6 py-12">
      <a className="font-display text-xl font-semibold text-cream" href="/">
        Sadhana Labs
      </a>
      <section className="mt-10 border border-cream/20 bg-charcoal-soft p-6 sm:p-8">
        <p className="font-mono text-xs uppercase tracking-[0.18em] text-signal">
          Account access
        </p>
        <h1 className="mt-3 font-display text-4xl font-semibold tracking-tight text-cream">
          Start your practice.
        </h1>
        <p className="mt-4 text-sm leading-relaxed text-cream/65">
          Sign in with an account, or use the local DEMO fixture. DEMO changes
          are stored only in your configured local API database.
        </p>

        {authEnabled && (
          <>
            <form className="mt-7 space-y-3" onSubmit={(event) => void handleEmailSubmit(event)}>
              <label className="block text-sm text-cream" htmlFor="email">
                Email address
              </label>
              <input
                autoComplete="email"
                className="min-h-11 w-full border border-cream/25 bg-charcoal px-3 text-cream placeholder:text-cream/40 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-signal"
                id="email"
                onChange={(event) => setEmail(event.target.value)}
                required
                type="email"
                value={email}
              />
              <button
                className="min-h-11 w-full bg-signal px-4 font-semibold text-charcoal disabled:opacity-50"
                disabled={pending}
                type="submit"
              >
                Email me a sign-in link
              </button>
            </form>
            <div className="mt-4 grid grid-cols-2 gap-3">
              {(['google', 'github'] as const).map((provider) => (
                <button
                  className="min-h-11 border border-cream/25 px-3 text-sm text-cream hover:border-signal disabled:opacity-50"
                  disabled={pending}
                  key={provider}
                  onClick={() => void handleProvider(provider)}
                  type="button"
                >
                  Continue with {provider === 'google' ? 'Google' : 'GitHub'}
                </button>
              ))}
            </div>
          </>
        )}

        {message && (
          <p className="mt-4 text-sm text-signal" role="status">
            {message}
          </p>
        )}
        {authError && (
          <p className="mt-4 text-sm text-red-300" role="alert">
            {authError}
          </p>
        )}
        {error && (
          <p className="mt-4 text-sm text-red-300" role="alert">
            {error}
          </p>
        )}
        {!import.meta.env.PROD && import.meta.env.VITE_APP_ENV !== 'production' && (
          <div className="mt-7 border-t border-cream/15 pt-5">
            <p className="font-mono text-xs uppercase tracking-widest text-cream/55">
              Local development only
            </p>
            <button
              className="mt-3 min-h-11 w-full border-2 border-signal px-4 font-semibold text-signal hover:bg-signal hover:text-charcoal focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-signal"
              onClick={handleDemo}
              type="button"
            >
              Continue with local DEMO
            </button>
          </div>
        )}
      </section>
      <a className="mt-6 text-sm text-cream/60 underline" href="/">
        Back to overview
      </a>
    </main>
  )
}
