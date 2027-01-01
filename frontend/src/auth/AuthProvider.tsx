import {
  useEffect,
  useMemo,
  useState,
  type ReactNode,
} from 'react'
import {
  AuthContext,
  type AuthContextValue,
  type AuthUser,
} from './AuthContext'
import { getSupabaseClient, isSupabaseConfigured } from '../lib/supabase'

const DEMO_SESSION_KEY = 'sadhana-local-demo-session'
const DEMO_USER_ID = '00000000-0000-4000-8000-000000000001'

function demoEnabled(): boolean {
  return !import.meta.env.PROD && import.meta.env.VITE_APP_ENV !== 'production'
}

export function AuthProvider({ children }: { children: ReactNode }) {
  const [isDemo, setIsDemo] = useState(
    () => demoEnabled() && sessionStorage.getItem(DEMO_SESSION_KEY) === 'true',
  )
  const [user, setUser] = useState<AuthUser | null>(() =>
    demoEnabled() && sessionStorage.getItem(DEMO_SESSION_KEY) === 'true'
      ? { id: DEMO_USER_ID, email: 'demo@sadhana.local' }
      : null,
  )
  const [isLoading, setIsLoading] = useState(
    () =>
      !(demoEnabled() && sessionStorage.getItem(DEMO_SESSION_KEY) === 'true') &&
      isSupabaseConfigured,
  )
  const [authError, setAuthError] = useState('')

  useEffect(() => {
    if (demoEnabled() && sessionStorage.getItem(DEMO_SESSION_KEY) === 'true') {
      return
    }

    if (!isSupabaseConfigured) {
      return
    }

    let active = true
    let unsubscribe: (() => void) | null = null

    void getSupabaseClient()
      .then((client) => {
        if (!client || !active) return
        const {
          data: { subscription },
        } = client.auth.onAuthStateChange((_event, session) => {
          if (active) {
            setUser(session?.user ?? null)
            setIsDemo(false)
            setIsLoading(false)
          }
        })
        unsubscribe = () => subscription.unsubscribe()
      })
      .catch((reason: unknown) => {
        if (!active) return
        setAuthError(
          reason instanceof Error ? reason.message : 'Account access could not be initialized.',
        )
        setIsLoading(false)
      })
    return () => {
      active = false
      unsubscribe?.()
    }
  }, [])

  const value = useMemo<AuthContextValue>(
    () => ({
      user,
      isLoading,
      isDemo,
      authEnabled: isSupabaseConfigured,
      authError,
      startDemo: () => {
        if (!demoEnabled()) return
        sessionStorage.setItem(DEMO_SESSION_KEY, 'true')
        setUser({ id: DEMO_USER_ID, email: 'demo@sadhana.local' })
        setIsDemo(true)
        setAuthError('')
      },
      signInWithEmail: async (email) => {
        const client = await getSupabaseClient()
        if (!client) throw new Error('Supabase Auth is not configured.')
        const { error } = await client.auth.signInWithOtp({
          email,
          options: {
            emailRedirectTo: `${window.location.origin}/auth/callback`,
          },
        })
        if (error) throw error
      },
      signInWithProvider: async (provider) => {
        const client = await getSupabaseClient()
        if (!client) throw new Error('Supabase Auth is not configured.')
        const { error } = await client.auth.signInWithOAuth({
          provider,
          options: { redirectTo: `${window.location.origin}/auth/callback` },
        })
        if (error) throw error
      },
      signOut: async () => {
        sessionStorage.removeItem(DEMO_SESSION_KEY)
        setIsDemo(false)
        setUser(null)
        const client = isDemo ? null : await getSupabaseClient()
        if (client) {
          const { error } = await client.auth.signOut()
          if (error) throw error
        }
      },
    }),
    [authError, isDemo, isLoading, user],
  )

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>
}
