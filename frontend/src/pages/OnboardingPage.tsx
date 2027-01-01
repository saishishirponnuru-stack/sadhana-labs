import { useEffect, useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { EmptyState } from '../components/EmptyState'
import { api, type Profile, type Skill, type TargetRole } from '../lib/api'

const STEPS = [
  'welcome',
  'target_roles',
  'claimed_skills',
  'leetcode',
  'github',
  'preferences',
  'complete',
] as const

type Step = (typeof STEPS)[number]

export function OnboardingPage() {
  const [profile, setProfile] = useState<Profile | null>(null)
  const [targets, setTargets] = useState<TargetRole[]>([])
  const [skills, setSkills] = useState<Skill[]>([])
  const [step, setStep] = useState<Step>('welcome')
  const [title, setTitle] = useState('')
  const [company, setCompany] = useState('')
  const [claims, setClaims] = useState<Record<string, number>>({})
  const [leetcodeUsername, setLeetcodeUsername] = useState('')
  const [timezone, setTimezone] = useState('Asia/Kolkata')
  const [dailyBudget, setDailyBudget] = useState(120)
  const [error, setError] = useState('')
  const [loading, setLoading] = useState(true)
  const [pending, setPending] = useState(false)
  const navigate = useNavigate()

  useEffect(() => {
    let active = true
    void Promise.all([api.getProfile(), api.listTargets(), api.listSkills()])
      .then(([nextProfile, nextTargets, nextSkills]) => {
        if (!active) return
        setProfile(nextProfile)
        setTargets(nextTargets)
        setSkills(nextSkills)
        setTimezone(nextProfile.timezone)
        setDailyBudget(nextProfile.settings.daily_budget_minutes ?? 120)
        const currentStep = STEPS.includes(nextProfile.onboarding_step as Step)
          ? (nextProfile.onboarding_step as Step)
          : 'welcome'
        setStep(currentStep)
        if (currentStep === 'complete') navigate('/app', { replace: true })
      })
      .catch((reason: unknown) => {
        if (active) setError(reason instanceof Error ? reason.message : 'Could not load onboarding.')
      })
      .finally(() => {
        if (active) setLoading(false)
      })
    return () => {
      active = false
    }
  }, [navigate])

  async function advance(nextStep: Step) {
    setPending(true)
    setError('')
    try {
      const nextProfile = await api.updateOnboardingStep(nextStep)
      setProfile(nextProfile)
      setStep(nextStep)
      if (nextStep === 'complete') navigate('/app', { replace: true })
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : 'Could not save your progress.')
    } finally {
      setPending(false)
    }
  }

  async function saveTargets() {
    if (!title.trim()) {
      await advance('claimed_skills')
      return
    }
    setPending(true)
    setError('')
    try {
      const target = await api.createTarget({
        title: title.trim(),
        ...(company.trim() ? { company: company.trim() } : {}),
      })
      setTargets((current) => [...current, target])
      setTitle('')
      setCompany('')
      await advance('claimed_skills')
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : 'Could not save this target.')
      setPending(false)
    }
  }

  async function saveClaims() {
    setPending(true)
    setError('')
    try {
      const selected = Object.entries(claims).map(([skill_id, claimed_level]) => ({
        skill_id,
        claimed_level,
      }))
      if (selected.length > 0) await api.setClaimedSkills(selected)
      await advance('leetcode')
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : 'Could not save skill claims.')
      setPending(false)
    }
  }

  async function saveLeetCodeAndContinue() {
    setPending(true)
    setError('')
    try {
      if (leetcodeUsername.trim()) await api.connectLeetCode(leetcodeUsername.trim())
      const nextProfile = await api.updateOnboardingStep('github')
      setProfile(nextProfile)
      setStep('github')
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : 'LeetCode username could not be saved.')
    } finally {
      setPending(false)
    }
  }

  async function savePreferences() {
    setPending(true)
    setError('')
    try {
      await api.updateProfile({
        timezone,
        settings: { daily_budget_minutes: dailyBudget },
      })
      await advance('complete')
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : 'Could not save preferences.')
      setPending(false)
    }
  }

  if (loading) {
    return (
      <main className="grid min-h-[calc(100svh-4rem)] place-items-center" aria-busy="true">
        <p className="font-mono text-sm text-cream/70">Loading your setup…</p>
      </main>
    )
  }

  if (!profile) {
    return (
      <main className="mx-auto max-w-2xl px-6 py-12">
        <EmptyState title="Your setup could not be loaded">
          <p>{error}</p>
          <Link className="mt-3 inline-block text-signal underline" to="/app">
            Return to practice space
          </Link>
        </EmptyState>
      </main>
    )
  }

  const stepIndex = STEPS.indexOf(step)

  return (
    <main className="mx-auto w-full max-w-3xl px-5 py-10 sm:px-8">
      <div className="mb-8 flex items-center justify-between gap-4">
        <p className="font-mono text-xs uppercase tracking-widest text-signal">
          Setup · Step {stepIndex + 1} of {STEPS.length}
        </p>
        <Link className="text-sm text-cream/60 underline" to="/app">
          Save and leave
        </Link>
      </div>
      <div aria-label={`Step ${stepIndex + 1} of ${STEPS.length}`} className="mb-8 h-1 bg-cream/15">
        <div className="h-full bg-signal" style={{ width: `${((stepIndex + 1) / STEPS.length) * 100}%` }} />
      </div>

      {step === 'welcome' && (
        <section>
          <h1 className="font-display text-4xl font-semibold text-cream sm:text-5xl">
            A practice plan starts with your goals.
          </h1>
          <p className="mt-4 max-w-2xl leading-relaxed text-cream/65">
            Add only what you choose. Your skill claims are self-reported and
            remain separate from demonstrated evidence.
          </p>
          <button className="primary-button mt-8" onClick={() => void advance('target_roles')} type="button">
            Set up my goals
          </button>
        </section>
      )}

      {step === 'target_roles' && (
        <section>
          <h1 className="page-heading">What roles are you preparing for?</h1>
          <p className="page-intro">Targets are private, user-entered goals. You can skip this and add them later in Settings.</p>
          {targets.length > 0 && (
            <ul className="my-5 space-y-2" aria-label="Saved target roles">
              {targets.map((target) => (
                <li className="border border-cream/15 px-4 py-3 text-sm" key={target.id}>
                  {target.title}{target.company ? ` · ${target.company}` : ''}
                </li>
              ))}
            </ul>
          )}
          <div className="mt-6 grid gap-4 sm:grid-cols-2">
            <label className="form-label">
              Role title
              <input className="form-input" onChange={(event) => setTitle(event.target.value)} value={title} />
            </label>
            <label className="form-label">
              Company (optional)
              <input className="form-input" onChange={(event) => setCompany(event.target.value)} value={company} />
            </label>
          </div>
          <div className="mt-7 flex flex-wrap gap-3">
            <button className="primary-button" disabled={pending} onClick={() => void saveTargets()} type="button">
              {title.trim() ? 'Save target and continue' : 'Continue without a target'}
            </button>
            {title.trim() && (
              <button className="secondary-button" disabled={pending} onClick={() => void advance('claimed_skills')} type="button">
                Skip for now
              </button>
            )}
          </div>
        </section>
      )}

      {step === 'claimed_skills' && (
        <section>
          <h1 className="page-heading">What skills do you claim today?</h1>
          <p className="page-intro">
            These are your self-assessments, not measured proficiency. You can skip claims; this never creates evidence.
          </p>
          {skills.length === 0 ? (
            <EmptyState title="No skill taxonomy is available">
              Continue without claims. The catalog can be added when the API is available.
            </EmptyState>
          ) : (
            <ul className="mt-6 divide-y divide-cream/10 border-y border-cream/10">
              {skills.map((skill) => (
                <li className="flex flex-wrap items-center justify-between gap-3 py-3" key={skill.id}>
                  <label className="flex min-h-11 items-center gap-3 text-sm text-cream">
                    <input
                      checked={claims[skill.id] !== undefined}
                      className="size-4 accent-[var(--primary)]"
                      onChange={(event) => {
                        setClaims((current) => {
                          const updated = { ...current }
                          if (event.target.checked) updated[skill.id] = 3
                          else delete updated[skill.id]
                          return updated
                        })
                      }}
                      type="checkbox"
                    />
                    {skill.name}
                  </label>
                  {claims[skill.id] !== undefined && (
                    <label className="text-xs text-cream/60">
                      Self-rating
                      <select
                        aria-label={`${skill.name} self-rating`}
                        className="ml-2 min-h-9 border border-cream/25 bg-charcoal px-2 text-cream"
                        onChange={(event) => setClaims((current) => ({ ...current, [skill.id]: Number(event.target.value) }))}
                        value={claims[skill.id]}
                      >
                        {[1, 2, 3, 4, 5].map((level) => <option key={level} value={level}>{level}</option>)}
                      </select>
                    </label>
                  )}
                </li>
              ))}
            </ul>
          )}
          <div className="mt-7 flex flex-wrap gap-3">
            <button className="primary-button" disabled={pending} onClick={() => void saveClaims()} type="button">
              Save claims and continue
            </button>
            <button className="secondary-button" disabled={pending} onClick={() => { setClaims({}); void advance('leetcode') }} type="button">
              Skip claims
            </button>
          </div>
        </section>
      )}

      {(step === 'leetcode' || step === 'github') && (
        <section>
          <h1 className="page-heading">
            {step === 'leetcode' ? 'Connect an optional LeetCode username.' : 'GitHub project defense comes later.'}
          </h1>
          <p className="page-intro">
            {step === 'leetcode'
              ? 'Only public problem metadata can be synced. This does not verify username ownership. Never provide a password or session cookie; you can also skip and connect later.'
              : 'No GitHub repository data was imported or indexed. You can continue without connecting.'}
          </p>
          {step === 'leetcode' ? (
            <>
              <label className="form-label mt-6 block max-w-lg">
                Public username
                <input
                  autoComplete="off"
                  className="form-input mt-2"
                  maxLength={64}
                  onChange={(event) => setLeetcodeUsername(event.target.value)}
                  value={leetcodeUsername}
                />
              </label>
              <div className="mt-6 flex flex-wrap gap-3">
                <button
                  className="primary-button"
                  disabled={pending || !leetcodeUsername.trim()}
                  onClick={() => void saveLeetCodeAndContinue()}
                  type="button"
                >
                  Save username and continue
                </button>
                <button
                  className="secondary-button"
                  disabled={pending}
                  onClick={() => void advance('github')}
                  type="button"
                >
                  Skip for now
                </button>
              </div>
            </>
          ) : (
            <button
              className="primary-button mt-7"
              disabled={pending}
              onClick={() => void advance('preferences')}
              type="button"
            >
              Continue without connecting
            </button>
          )}
        </section>
      )}

      {step === 'preferences' && (
        <section>
          <h1 className="page-heading">Choose your practice preferences.</h1>
          <p className="page-intro">These settings guide future planning. They do not create a plan or activity history.</p>
          <div className="mt-6 grid gap-4 sm:grid-cols-2">
            <label className="form-label">
              Time zone (IANA)
              <input className="form-input" onChange={(event) => setTimezone(event.target.value)} value={timezone} />
            </label>
            <label className="form-label">
              Daily time budget
              <select className="form-input" onChange={(event) => setDailyBudget(Number(event.target.value))} value={dailyBudget}>
                {[30, 60, 90, 120, 180, 240].map((minutes) => (
                  <option key={minutes} value={minutes}>{minutes} minutes</option>
                ))}
              </select>
            </label>
          </div>
          <button className="primary-button mt-7" disabled={pending} onClick={() => void savePreferences()} type="button">
            Save and finish setup
          </button>
        </section>
      )}

      {error && (
        <p className="mt-6 border border-red-300/40 px-4 py-3 text-sm text-red-200" role="alert">
          {error}
        </p>
      )}
    </main>
  )
}
