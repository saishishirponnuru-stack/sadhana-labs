import { useCallback, useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { EmptyState } from '../components/EmptyState'
import { api, type DailyPlan, type LeetCodeAccountStatus, type Profile, type UserSkill } from '../lib/api'

export function DashboardPage() {
  const [profile, setProfile] = useState<Profile | null>(null)
  const [plan, setPlan] = useState<DailyPlan | null>(null)
  const [skills, setSkills] = useState<UserSkill[]>([])
  const [leetcodeStatus, setLeetCodeStatus] = useState<LeetCodeAccountStatus | null>(null)
  const [error, setError] = useState('')
  const [pending, setPending] = useState(false)

  const load = useCallback(async () => {
    try {
      const [nextProfile, nextPlan, nextSkills, nextLeetCodeStatus] = await Promise.all([
        api.getProfile(),
        api.getTodayPlan(),
        api.getUserSkills(),
        api.getLeetCodeStatus(),
      ])
      setProfile(nextProfile)
      setPlan(nextPlan)
      setSkills(nextSkills)
      setLeetCodeStatus(nextLeetCodeStatus)
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : 'Could not load your practice data.')
    }
  }, [])

  useEffect(() => {
    // oxlint-disable-next-line react/set-state-in-effect -- Fetch route data after mount.
    void load()
  }, [load])

  async function generatePlan() {
    setPending(true)
    setError('')
    try {
      setPlan(await api.regenerateTodayPlan())
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : 'Could not generate the plan.')
    } finally {
      setPending(false)
    }
  }

  if (!profile && !error) {
    return (
      <main className="mx-auto grid min-h-[calc(100svh-4rem)] max-w-6xl place-items-center px-6" aria-busy="true">
        <p className="font-mono text-sm text-cream/70">Loading your practice data…</p>
      </main>
    )
  }

  return (
    <main className="mx-auto w-full max-w-6xl px-5 py-10 sm:px-8">
      <div className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <p className="font-mono text-xs uppercase tracking-[0.18em] text-signal">Practice space</p>
          <h1 className="mt-2 font-display text-4xl font-semibold text-cream">
            {profile?.display_name ? `Welcome, ${profile.display_name}.` : 'Your practice, grounded in evidence.'}
          </h1>
          <p className="mt-3 max-w-2xl text-sm leading-relaxed text-cream/60">
            Claims are self-reported. Demonstrated proficiency appears only when supported by eligible evidence.
          </p>
        </div>
        {profile?.onboarding_step !== 'complete' && (
          <Link className="secondary-button" to="/onboarding">Continue setup</Link>
        )}
      </div>

      {error && (
        <div className="mt-7" role="alert">
          <EmptyState title="Practice data could not be loaded">
            <p>{error}</p>
            <button
              className="mt-3 text-signal underline"
              onClick={() => {
                setError('')
                void load()
              }}
              type="button"
            >
              Try again
            </button>
          </EmptyState>
        </div>
      )}

      <div className="mt-8 grid gap-6 lg:grid-cols-[1.15fr_0.85fr]">
        <section className="border border-cream/15 p-5 sm:p-6" aria-labelledby="plan-heading">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div>
              <p className="font-mono text-xs uppercase tracking-widest text-cream/50">Today</p>
              <h2 className="mt-1 font-display text-2xl font-semibold text-cream" id="plan-heading">Practice priorities</h2>
            </div>
            {plan?.generated_by === 'deterministic' && (
              <span className="border border-signal/50 px-2 py-1 font-mono text-[0.65rem] uppercase tracking-widest text-signal">
                Deterministic
              </span>
            )}
          </div>
          {!plan || plan.status === 'not_generated' ? (
            <div className="mt-5">
              <EmptyState title="No plan has been generated today">
                Generate from available evidence and revision state. If there are no eligible activities, the plan will say so.
              </EmptyState>
              <button className="primary-button mt-4" disabled={pending || Boolean(error)} onClick={() => void generatePlan()} type="button">
                {pending ? 'Generating…' : 'Generate today’s plan'}
              </button>
            </div>
          ) : plan.items.length === 0 ? (
            <div className="mt-5 space-y-4">
              <EmptyState title="No eligible activities are available">
                {plan.rationale}
              </EmptyState>
              {plan.notices.map((notice) => <p className="text-xs text-cream/50" key={notice}>{notice}</p>)}
            </div>
          ) : (
            <ol className="mt-5 divide-y divide-cream/10">
              {plan.items.map((item, index) => (
                <li className="flex gap-4 py-4" key={item.id ?? `${item.title}-${index}`}>
                  <span className="font-mono text-sm text-signal">{String(index + 1).padStart(2, '0')}</span>
                  <div>
                    <h3 className="font-medium text-cream">{item.title}</h3>
                    <p className="mt-1 text-xs text-cream/55">{item.est_minutes} min · {item.rationale}</p>
                  </div>
                </li>
              ))}
            </ol>
          )}
        </section>

        <section className="border border-cream/15 p-5 sm:p-6" aria-labelledby="skills-heading">
          <p className="font-mono text-xs uppercase tracking-widest text-cream/50">Profile evidence</p>
          <h2 className="mt-1 font-display text-2xl font-semibold text-cream" id="skills-heading">Skills</h2>
          {skills.length === 0 ? (
            <div className="mt-5">
              <EmptyState title="No skill claims or evidence yet">
                Add optional self-assessments in setup. A claim does not count as demonstrated proficiency.
              </EmptyState>
              <Link className="mt-4 inline-block text-sm text-signal underline" to="/onboarding">Review setup</Link>
            </div>
          ) : (
            <ul className="mt-4 divide-y divide-cream/10">
              {skills.map((skill) => (
                <li className="py-3" key={skill.id}>
                  <p className="font-medium text-cream">{skill.name}</p>
                  <p className="mt-1 text-xs text-cream/60">
                    {skill.claimed_level === null ? 'No self-reported claim' : `Claimed: ${skill.claimed_level}/5 (self-reported)`}
                  </p>
                  <p className="mt-1 text-xs text-signal">
                    {skill.evidence_count === 0 || skill.demonstrated === null
                      ? 'Demonstrated: Not yet assessed'
                      : `Demonstrated: ${(skill.demonstrated * 100).toFixed(0)}% · ${skill.evidence_count} evidence event${skill.evidence_count === 1 ? '' : 's'}`}
                  </p>
                </li>
              ))}
            </ul>
          )}
        </section>
      </div>

      <section className="mt-6 grid gap-6 sm:grid-cols-2" aria-label="Other practice signals">
        <EmptyState title="LeetCode practice streak">
          {leetcodeStatus
            ? `${leetcodeStatus.streak} consecutive accepted-submission day${leetcodeStatus.streak === 1 ? '' : 's'} in ${leetcodeStatus.streak_timezone}; includes self-reported imports.`
            : 'No LeetCode activity basis is available.'}
          <Link className="mt-3 inline-block text-sm text-signal underline" to="/app/leetcode">
            Manage LeetCode evidence
          </Link>
        </EmptyState>
        <EmptyState title="Approvals">No approval workflow is available in this phase.</EmptyState>
      </section>
    </main>
  )
}
