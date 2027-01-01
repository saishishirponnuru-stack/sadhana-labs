import { useCallback, useEffect, useState } from 'react'
import { EmptyState } from '../components/EmptyState'
import {
  api,
  type LeetCodeAccountStatus,
  type LeetCodeDailyState,
  type LeetCodeSubmission,
  type LeetCodeSyncJob,
} from '../lib/api'

function isFinished(job: LeetCodeSyncJob) {
  return ['completed', 'failed', 'cancelled'].includes(job.status)
}

export function LeetCodePage() {
  const [status, setStatus] = useState<LeetCodeAccountStatus | null>(null)
  const [daily, setDaily] = useState<LeetCodeDailyState | null>(null)
  const [submissions, setSubmissions] = useState<LeetCodeSubmission[]>([])
  const [job, setJob] = useState<LeetCodeSyncJob | null>(null)
  const [username, setUsername] = useState('')
  const [format, setFormat] = useState<'csv' | 'json'>('json')
  const [content, setContent] = useState('')
  const [error, setError] = useState('')
  const [message, setMessage] = useState('')
  const [loading, setLoading] = useState(true)
  const [pending, setPending] = useState(false)
  const [confirmDisconnect, setConfirmDisconnect] = useState(false)

  const load = useCallback(async () => {
    const [nextStatus, nextDaily, nextSubmissions] = await Promise.all([
      api.getLeetCodeStatus(),
      api.getLeetCodeDaily(),
      api.listLeetCodeSubmissions(),
    ])
    setStatus(nextStatus)
    setDaily(nextDaily)
    setSubmissions(nextSubmissions)
    setUsername(nextStatus.username ?? '')
    setJob(nextStatus.latest_job)
  }, [])

  useEffect(() => {
    let active = true
    // oxlint-disable-next-line react/set-state-in-effect -- Load this route's remote account state.
    void load()
      .catch((reason: unknown) => {
        if (active) setError(reason instanceof Error ? reason.message : 'LeetCode data could not be loaded.')
      })
      .finally(() => {
        if (active) setLoading(false)
      })
    return () => {
      active = false
    }
  }, [load])

  useEffect(() => {
    if (!job || isFinished(job)) return
    const timer = window.setTimeout(() => {
      void api.getLeetCodeSyncJob(job.id)
        .then((nextJob) => {
          setJob(nextJob)
          if (isFinished(nextJob)) {
            if (nextJob.status === 'completed') {
              setMessage(
                `Sync complete: ${nextJob.stats.inserted ?? 0} new submissions; ${nextJob.stats.evidence_created ?? 0} evidence events.`,
              )
              void Promise.all([api.getLeetCodeStatus(), api.listLeetCodeSubmissions()])
                .then(([nextStatus, nextSubmissions]) => {
                  setStatus(nextStatus)
                  setSubmissions(nextSubmissions)
                })
                .catch((reason: unknown) => {
                  setError(reason instanceof Error ? reason.message : 'Updated LeetCode data could not be loaded.')
                })
            } else {
              setMessage('Sync did not complete. Existing evidence was not changed.')
            }
          }
        })
        .catch((reason: unknown) => {
          setError(reason instanceof Error ? reason.message : 'Sync status could not be loaded.')
        })
    }, 1000)
    return () => window.clearTimeout(timer)
  }, [job])

  async function refresh() {
    setError('')
    setMessage('')
    setPending(true)
    try {
      await load()
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : 'LeetCode data could not be refreshed.')
    } finally {
      setPending(false)
    }
  }

  async function connect() {
    setPending(true)
    setError('')
    setMessage('')
    try {
      const nextStatus = await api.connectLeetCode(username.trim())
      setStatus(nextStatus)
      setMessage('Username saved. Public metadata sync does not verify account ownership.')
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : 'Username could not be saved.')
    } finally {
      setPending(false)
    }
  }

  async function startSync() {
    setPending(true)
    setError('')
    setMessage('')
    try {
      setJob(await api.syncLeetCode())
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : 'Sync could not be started.')
    } finally {
      setPending(false)
    }
  }

  async function confirmDaily() {
    if (!daily?.challenge) return
    setPending(true)
    setError('')
    setMessage('')
    try {
      const result = await api.confirmLeetCodeDaily()
      setMessage(
        result.duplicates
          ? 'This challenge was already recorded.'
          : 'Recorded as self-reported evidence. It is not a provider-verified acceptance.',
      )
      await load()
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : 'Challenge confirmation could not be saved.')
    } finally {
      setPending(false)
    }
  }

  async function importSubmissions() {
    setPending(true)
    setError('')
    setMessage('')
    try {
      const result = await api.importLeetCodeSubmissions(format, content)
      setMessage(
        `Imported ${result.imported}; ${result.duplicates} duplicate. Evidence is labeled self-reported.`,
      )
      setContent('')
      await load()
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : 'Import could not be processed.')
    } finally {
      setPending(false)
    }
  }

  async function disconnect() {
    setPending(true)
    setError('')
    try {
      const result = await api.disconnectLeetCode()
      setMessage(result.message)
      setConfirmDisconnect(false)
      await load()
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : 'LeetCode could not be disconnected.')
    } finally {
      setPending(false)
    }
  }

  if (loading) {
    return (
      <main className="mx-auto grid min-h-[calc(100svh-4rem)] max-w-5xl place-items-center px-6" aria-busy="true">
        <p className="font-mono text-sm text-cream/70">Loading LeetCode status…</p>
      </main>
    )
  }

  return (
    <main className="mx-auto w-full max-w-5xl px-5 py-10 sm:px-8">
      <header className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <p className="font-mono text-xs uppercase tracking-[0.18em] text-signal">Evidence source</p>
          <h1 className="mt-2 font-display text-4xl font-semibold text-cream">LeetCode practice</h1>
          <p className="mt-3 max-w-2xl text-sm leading-relaxed text-cream/60">
            Public problem metadata only. Never enter a LeetCode password, session cookie, statement,
            editorial, or solution.
          </p>
        </div>
        <button className="secondary-button" disabled={pending} onClick={() => void refresh()} type="button">
          Refresh status
        </button>
      </header>

      {error && <p className="mt-6 border border-red-300/50 p-4 text-sm text-red-100" role="alert">{error}</p>}
      {message && <p className="mt-6 border border-signal/40 p-4 text-sm text-cream" role="status">{message}</p>}
      {status && (
        <p className="mt-6 border border-cream/15 p-4 text-sm leading-relaxed text-cream/70">
          {status.evidence_note}
        </p>
      )}

      <div className="mt-7 grid gap-6 lg:grid-cols-2">
        <section className="border border-cream/15 p-5 sm:p-6" aria-labelledby="account-heading">
          <p className="font-mono text-xs uppercase tracking-widest text-cream/50">Connection</p>
          <h2 className="mt-1 font-display text-2xl font-semibold text-cream" id="account-heading">Public username</h2>
          <label className="form-label mt-5 block">
            LeetCode username
            <input
              autoComplete="off"
              className="form-input mt-2"
              maxLength={64}
              onChange={(event) => setUsername(event.target.value)}
              value={username}
            />
          </label>
          <div className="mt-4 flex flex-wrap gap-3">
            <button className="primary-button" disabled={pending || !username.trim()} onClick={() => void connect()} type="button">
              Save username
            </button>
            <button
              className="secondary-button"
              disabled={pending || !status?.public_sync_enabled || !status?.connected || (job !== null && !isFinished(job))}
              onClick={() => void startSync()}
              type="button"
            >
              {job && !isFinished(job) ? 'Sync queued…' : 'Sync public metadata'}
            </button>
          </div>
          <p className="mt-4 text-xs leading-relaxed text-cream/55">
            State: <span className="font-mono text-signal">{status?.sync_status ?? 'disconnected'}</span>
            {status?.last_synced_at && ` · Last successful sync ${new Date(status.last_synced_at).toLocaleString()}`}
          </p>
          {!status?.public_sync_enabled && (
            <p className="mt-3 text-xs text-cream/55">
              Public sync is disabled by the backend feature flag. Manual import remains available.
            </p>
          )}
          {status?.connected && (
            <div className="mt-4">
              {confirmDisconnect ? (
                <div className="flex flex-wrap items-center gap-3">
                  <p className="text-xs text-cream/60">Submission details will be removed; immutable evidence remains.</p>
                  <button className="secondary-button" disabled={pending} onClick={() => void disconnect()} type="button">
                    Confirm disconnect
                  </button>
                  <button className="text-sm text-cream/60 underline" onClick={() => setConfirmDisconnect(false)} type="button">
                    Keep connection
                  </button>
                </div>
              ) : (
                <button className="text-sm text-cream/60 underline" onClick={() => setConfirmDisconnect(true)} type="button">
                  Disconnect LeetCode
                </button>
              )}
            </div>
          )}
          {job && (
            <p className="mt-3 text-xs text-cream/55" role="status">
              Latest job: {job.status}{job.error ? ` (${job.error})` : ''}
            </p>
          )}
        </section>

        <section className="border border-cream/15 p-5 sm:p-6" aria-labelledby="daily-heading">
          <p className="font-mono text-xs uppercase tracking-widest text-cream/50">Today</p>
          <h2 className="mt-1 font-display text-2xl font-semibold text-cream" id="daily-heading">Daily challenge</h2>
          {!daily || daily.state !== 'ready' || !daily.challenge ? (
            <div className="mt-5">
              <EmptyState title={daily?.state === 'disabled' ? 'Challenge metadata is disabled' : 'Challenge metadata unavailable'}>
                {daily?.message ?? 'No challenge metadata is available. Nothing is being substituted.'}
              </EmptyState>
            </div>
          ) : (
            <div className="mt-5">
              <p className="text-xs font-mono uppercase tracking-widest text-signal">
                {daily.challenge.challenge_date} · {daily.challenge.difficulty}
              </p>
              <h3 className="mt-2 font-display text-xl text-cream">{daily.challenge.title}</h3>
              <a className="mt-3 inline-block text-sm text-signal underline" href={daily.challenge.link} rel="noreferrer" target="_blank">
                Open problem on LeetCode
              </a>
              {daily.completed ? (
                <p className="mt-4 text-sm text-cream/65">
                  Recorded ({daily.completion_origin === 'sync' ? 'public metadata' : 'self-reported'}).
                </p>
              ) : (
                <button
                  className="primary-button mt-4"
                  disabled={pending}
                  onClick={() => void confirmDaily()}
                  type="button"
                >
                  I completed this · record self-reported
                </button>
              )}
            </div>
          )}
        </section>
      </div>

      <section className="mt-6 border border-cream/15 p-5 sm:p-6" aria-labelledby="import-heading">
        <p className="font-mono text-xs uppercase tracking-widest text-cream/50">Explicit confirmation</p>
        <h2 className="mt-1 font-display text-2xl font-semibold text-cream" id="import-heading">Import accepted submissions</h2>
        <p className="mt-2 text-sm text-cream/60">
          Use JSON or CSV metadata only. Every record must include <code>confirmed: true</code>;
          imports are self-reported and lower-weight. Limit: 100 records per import.
        </p>
        <label className="form-label mt-4 block">
          Format
          <select className="form-input mt-2" onChange={(event) => setFormat(event.target.value as 'csv' | 'json')} value={format}>
            <option value="json">JSON</option>
            <option value="csv">CSV</option>
          </select>
        </label>
        <label className="form-label mt-4 block">
          Metadata
          <textarea
            className="form-input mt-2 min-h-36 font-mono text-xs"
            maxLength={1_000_000}
            onChange={(event) => setContent(event.target.value)}
            placeholder={format === 'json'
              ? '[{"submission_id":"...","title_slug":"...","title":"...","difficulty":"easy|medium|hard","accepted_at":"ISO-8601","confirmed":true}]'
              : 'submission_id,title_slug,title,difficulty,accepted_at,confirmed'}
            value={content}
          />
        </label>
        <button className="primary-button mt-4" disabled={pending || !content.trim()} onClick={() => void importSubmissions()} type="button">
          Import confirmed metadata
        </button>
      </section>

      <section className="mt-6 border border-cream/15 p-5 sm:p-6" aria-labelledby="history-heading">
        <div className="flex flex-wrap items-end justify-between gap-4">
          <div>
            <p className="font-mono text-xs uppercase tracking-widest text-cream/50">Accepted submissions</p>
            <h2 className="mt-1 font-display text-2xl font-semibold text-cream" id="history-heading">Recent metadata</h2>
          </div>
          <p className="font-mono text-sm text-signal">
            {status?.streak ?? 0}-day streak · {status?.streak_timezone ?? 'UTC'}
          </p>
        </div>
        <p className="mt-2 text-xs text-cream/55">
          The streak includes provider-reported and self-reported accepted-submission metadata.
        </p>
        {submissions.length === 0 ? (
          <div className="mt-5">
            <EmptyState title="No accepted submissions recorded">
              No provider or import data is available yet. Nothing is inferred from profile claims.
            </EmptyState>
          </div>
        ) : (
          <ul className="mt-4 divide-y divide-cream/10">
            {submissions.map((submission) => (
              <li className="flex flex-wrap justify-between gap-3 py-3" key={`${submission.origin}-${submission.submission_id}`}>
                <div>
                  <a
                    className="font-medium text-cream underline decoration-cream/30 underline-offset-4"
                    href={`https://leetcode.com/problems/${encodeURIComponent(submission.title_slug)}/`}
                    rel="noreferrer"
                    target="_blank"
                  >
                    {submission.title}
                  </a>
                  <p className="mt-1 text-xs text-cream/55">
                    {submission.difficulty} · {new Date(submission.accepted_at).toLocaleString()}
                  </p>
                </div>
                <span className="font-mono text-xs uppercase tracking-widest text-signal">
                  {submission.origin === 'sync' ? 'Public metadata' : 'Self-reported'}
                </span>
              </li>
            ))}
          </ul>
        )}
      </section>
    </main>
  )
}
