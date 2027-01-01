import { useCallback, useEffect, useState, type FormEvent } from 'react'
import { api, type Profile, type TargetRole } from '../lib/api'
import { EmptyState } from '../components/EmptyState'

export function SettingsPage() {
  const [profile, setProfile] = useState<Profile | null>(null)
  const [targets, setTargets] = useState<TargetRole[]>([])
  const [displayName, setDisplayName] = useState('')
  const [timezone, setTimezone] = useState('Asia/Kolkata')
  const [graduationYear, setGraduationYear] = useState('')
  const [title, setTitle] = useState('')
  const [company, setCompany] = useState('')
  const [error, setError] = useState('')
  const [message, setMessage] = useState('')
  const [pending, setPending] = useState(false)

  const load = useCallback(async () => {
    try {
      const [nextProfile, nextTargets] = await Promise.all([api.getProfile(), api.listTargets()])
      setProfile(nextProfile)
      setTargets(nextTargets)
      setDisplayName(nextProfile.display_name ?? '')
      setTimezone(nextProfile.timezone)
      setGraduationYear(nextProfile.target_graduation_year?.toString() ?? '')
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : 'Could not load settings.')
    }
  }, [])

  // oxlint-disable-next-line react/set-state-in-effect -- Fetch route data after mount.
  useEffect(() => { void load() }, [load])

  async function saveProfile(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    setPending(true)
    setError('')
    setMessage('')
    try {
      const updated = await api.updateProfile({
        display_name: displayName.trim() || null,
        timezone,
        target_graduation_year: graduationYear ? Number(graduationYear) : null,
      })
      setProfile(updated)
      setMessage('Profile settings saved.')
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : 'Could not save settings.')
    } finally {
      setPending(false)
    }
  }

  async function addTarget(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (!title.trim()) return
    setPending(true)
    setError('')
    try {
      const created = await api.createTarget({
        title: title.trim(),
        ...(company.trim() ? { company: company.trim() } : {}),
      })
      setTargets((current) => [...current, created])
      setTitle('')
      setCompany('')
      setMessage('Target role saved.')
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : 'Could not save target role.')
    } finally {
      setPending(false)
    }
  }

  async function removeTarget(id: string) {
    setPending(true)
    setError('')
    try {
      await api.deleteTarget(id)
      setTargets((current) => current.filter((target) => target.id !== id))
      setMessage('Target role removed.')
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : 'Could not remove target role.')
    } finally {
      setPending(false)
    }
  }

  if (!profile && !error) {
    return <main className="mx-auto grid min-h-[calc(100svh-4rem)] max-w-4xl place-items-center px-6" aria-busy="true"><p className="text-sm text-cream/70">Loading settings…</p></main>
  }

  if (!profile) {
    return <main className="mx-auto max-w-4xl px-5 py-10"><EmptyState title="Settings could not be loaded"><p>{error}</p></EmptyState></main>
  }

  return (
    <main className="mx-auto w-full max-w-4xl px-5 py-10 sm:px-8">
      <p className="font-mono text-xs uppercase tracking-widest text-signal">Your account</p>
      <h1 className="mt-2 font-display text-4xl font-semibold text-cream">Profile and targets</h1>
      <p className="mt-3 text-sm text-cream/60">These are user-provided settings; they do not represent verified placement data.</p>

      {error && <p className="mt-5 text-sm text-red-200" role="alert">{error}</p>}
      {message && <p className="mt-5 text-sm text-signal" role="status">{message}</p>}

      <form className="mt-7 space-y-4 border border-cream/15 p-5" onSubmit={(event) => void saveProfile(event)}>
        <h2 className="font-display text-2xl font-semibold text-cream">Profile</h2>
        <div className="grid gap-4 sm:grid-cols-2">
          <label className="form-label">
            Display name
            <input className="form-input" maxLength={120} onChange={(event) => setDisplayName(event.target.value)} value={displayName} />
          </label>
          <label className="form-label">
            Time zone (IANA)
            <input className="form-input" maxLength={64} onChange={(event) => setTimezone(event.target.value)} required value={timezone} />
          </label>
          <label className="form-label">
            Target graduation year
            <input className="form-input" max={2100} min={2020} onChange={(event) => setGraduationYear(event.target.value)} type="number" value={graduationYear} />
          </label>
        </div>
        <button className="primary-button" disabled={pending} type="submit">Save profile</button>
      </form>

      <section className="mt-7 border border-cream/15 p-5">
        <h2 className="font-display text-2xl font-semibold text-cream">Target roles</h2>
        <form className="mt-4 grid gap-3 sm:grid-cols-[1fr_1fr_auto]" onSubmit={(event) => void addTarget(event)}>
          <label className="form-label">
            Role title
            <input className="form-input" maxLength={160} onChange={(event) => setTitle(event.target.value)} required value={title} />
          </label>
          <label className="form-label">
            Company (optional)
            <input className="form-input" maxLength={160} onChange={(event) => setCompany(event.target.value)} value={company} />
          </label>
          <button className="primary-button self-end" disabled={pending} type="submit">Add target</button>
        </form>
        {targets.length === 0 ? (
          <div className="mt-5"><EmptyState title="No target roles added">Add a role when it is useful for your planning.</EmptyState></div>
        ) : (
          <ul className="mt-5 divide-y divide-cream/10">
            {targets.map((target) => (
              <li className="flex items-center justify-between gap-4 py-3" key={target.id}>
                <span className="text-sm text-cream">{target.title}{target.company ? ` · ${target.company}` : ''}</span>
                <button className="min-h-10 px-2 text-sm text-cream/60 underline hover:text-red-200" disabled={pending} onClick={() => void removeTarget(target.id)} type="button">
                  Remove
                </button>
              </li>
            ))}
          </ul>
        )}
      </section>
    </main>
  )
}
