import { createContext } from 'react'
import type { User } from '@supabase/supabase-js'

export type AuthUser = Pick<User, 'id' | 'email'> | { id: string; email: string }
export type OAuthProvider = 'google' | 'github'

export interface AuthContextValue {
  user: AuthUser | null
  isLoading: boolean
  isDemo: boolean
  authEnabled: boolean
  authError: string
  startDemo: () => void
  signInWithEmail: (email: string) => Promise<void>
  signInWithProvider: (provider: OAuthProvider) => Promise<void>
  signOut: () => Promise<void>
}

export const AuthContext = createContext<AuthContextValue | null>(null)
