import { getSupabaseClient } from './supabase'

const API_BASE_URL = import.meta.env.VITE_API_BASE_URL ?? 'http://localhost:8000'
const DEMO_SESSION_KEY = 'sadhana-local-demo-session'

export interface Profile {
  user_id: string
  display_name: string | null
  timezone: string
  target_graduation_year: number | null
  onboarding_step: string
  settings: { daily_budget_minutes?: number; reminders_enabled?: boolean }
  created_at: string
  updated_at: string
}

export interface TargetRole {
  id: string
  title: string
  company: string | null
  deadline: string | null
  priority: number
  status: string
  created_at: string
  updated_at: string
}

export interface Skill {
  id: string
  slug: string
  name: string
  category: string
  half_life_days: number
}

export interface UserSkill extends Skill {
  claimed_level: number | null
  claimed_at: string | null
  demonstrated: number | null
  confidence: number
  evidence_count: number
  last_evidence_at: string | null
  gap: number | null
  model_version: string
  evidence_basis: string
}

export interface PlanItem {
  id: string | null
  kind: string
  title: string
  est_minutes: number
  priority_score: number
  rationale: string
  status: string
}

export interface DailyPlan {
  id: string | null
  plan_date: string
  generated_by: string
  rationale: string
  status: string
  budget_minutes: number
  total_minutes: number
  items: PlanItem[]
  notices: string[]
}

export interface LeetCodeAccountStatus {
  connected: boolean
  username: string | null
  sync_status: 'connected' | 'stale' | 'degraded' | 'disconnected'
  last_synced_at: string | null
  streak: number
  streak_timezone: string
  latest_job: LeetCodeSyncJob | null
  public_sync_enabled: boolean
  evidence_note: string
}

export interface LeetCodeSyncJob {
  id: string
  status: 'queued' | 'running' | 'completed' | 'failed' | 'cancelled'
  started_at: string | null
  finished_at: string | null
  error: string | null
  stats: Record<string, number>
}

export interface LeetCodeSubmission {
  submission_id: string
  title_slug: string
  title: string
  difficulty: 'easy' | 'medium' | 'hard'
  accepted_at: string
  origin: 'sync' | 'manual' | 'import'
}

export interface LeetCodeDailyChallenge {
  challenge_date: string
  title_slug: string
  title: string
  difficulty: 'easy' | 'medium' | 'hard'
  link: string
}

export interface LeetCodeDailyState {
  state: 'ready' | 'disabled' | 'unavailable'
  enabled: boolean
  challenge: LeetCodeDailyChallenge | null
  completed: boolean
  completion_origin: string | null
  message: string | null
}

export interface LeetCodeImportResult {
  received: number
  imported: number
  duplicates: number
  evidence_created: number
  evidence_label: 'self-reported'
}

interface APIErrorBody {
  code?: string
  message?: string
}

async function bearerToken(): Promise<string> {
  if (sessionStorage.getItem(DEMO_SESSION_KEY) === 'true') return 'demo'
  const client = await getSupabaseClient()
  if (!client) throw new Error('No authenticated session is available.')
  const { data, error } = await client.auth.getSession()
  if (error) throw error
  if (!data.session?.access_token) {
    throw new Error('Your session expired. Please sign in again.')
  }
  return data.session.access_token
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const token = await bearerToken()
  const response = await fetch(`${API_BASE_URL}${path}`, {
    ...init,
    headers: {
      Accept: 'application/json',
      ...(init?.body ? { 'Content-Type': 'application/json' } : {}),
      Authorization: `Bearer ${token}`,
      ...init?.headers,
    },
  })

  if (!response.ok) {
    const body = (await response.json().catch(() => ({}))) as APIErrorBody
    throw new Error(body.message ?? `Request failed (${response.status}).`)
  }

  if (response.status === 204) return undefined as T
  return (await response.json()) as T
}

function jsonBody(value: unknown): RequestInit {
  return { body: JSON.stringify(value) }
}

export const api = {
  getProfile: () => request<Profile>('/api/v1/me'),
  updateProfile: (value: Partial<Profile>) =>
    request<Profile>('/api/v1/me', {
      method: 'PATCH',
      ...jsonBody(value),
    }),
  updateOnboardingStep: (step: string) =>
    request<Profile>('/api/v1/me/onboarding/step', {
      method: 'POST',
      ...jsonBody({ step }),
    }),
  listTargets: () => request<TargetRole[]>('/api/v1/me/targets'),
  createTarget: (target: {
    title: string
    company?: string
    deadline?: string
    priority?: number
  }) =>
    request<TargetRole>('/api/v1/me/targets', {
      method: 'POST',
      ...jsonBody(target),
    }),
  updateTarget: (id: string, updates: Partial<TargetRole>) =>
    request<TargetRole>(`/api/v1/me/targets/${id}`, {
      method: 'PATCH',
      ...jsonBody(updates),
    }),
  deleteTarget: (id: string) =>
    request<void>(`/api/v1/me/targets/${id}`, { method: 'DELETE' }),
  listSkills: () => request<Skill[]>('/api/v1/skills'),
  getUserSkills: () => request<UserSkill[]>('/api/v1/me/skills'),
  setClaimedSkills: (skills: { skill_id: string; claimed_level: number }[]) =>
    request<UserSkill[]>('/api/v1/me/skills/claimed', {
      method: 'PUT',
      ...jsonBody({ skills }),
    }),
  getTodayPlan: () => request<DailyPlan>('/api/v1/me/plan/today'),
  regenerateTodayPlan: () =>
    request<DailyPlan>('/api/v1/me/plan/regenerate', { method: 'POST' }),
  getLeetCodeStatus: () => request<LeetCodeAccountStatus>('/api/v1/leetcode/status'),
  connectLeetCode: (username: string) =>
    request<LeetCodeAccountStatus>('/api/v1/leetcode/connect', {
      method: 'POST',
      ...jsonBody({ username }),
    }),
  syncLeetCode: () =>
    request<LeetCodeSyncJob>('/api/v1/leetcode/sync', { method: 'POST' }),
  getLeetCodeSyncJob: (jobId: string) =>
    request<LeetCodeSyncJob>(`/api/v1/leetcode/sync/${jobId}`),
  getLeetCodeDaily: () => request<LeetCodeDailyState>('/api/v1/leetcode/daily'),
  confirmLeetCodeDaily: () =>
    request<LeetCodeImportResult>('/api/v1/leetcode/daily/confirm', {
      method: 'POST',
      ...jsonBody({ confirmed: true }),
    }),
  importLeetCodeSubmissions: (format: 'csv' | 'json', content: string) =>
    request<LeetCodeImportResult>('/api/v1/leetcode/import', {
      method: 'POST',
      ...jsonBody({ format, content }),
    }),
  listLeetCodeSubmissions: () =>
    request<LeetCodeSubmission[]>('/api/v1/leetcode/submissions'),
  disconnectLeetCode: () =>
    request<{ disconnected: boolean; evidence_retained: boolean; message: string }>(
      '/api/v1/leetcode/disconnect',
      { method: 'DELETE' },
    ),
}
