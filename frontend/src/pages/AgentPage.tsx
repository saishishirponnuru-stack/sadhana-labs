import { type FormEvent, useCallback, useEffect, useState } from 'react'
import { useAuth } from '../auth/useAuth'

interface ApprovalRecord {
  id: string
  thread_id: string
  payload: {
    specialist?: string
    requested_action?: string
    summary?: string
  }
  status: 'pending' | 'approved' | 'rejected' | 'expired'
  expires_at: string
  decided_at: string | null
  created_at: string
}

interface AgentResult {
  thread_id: string
  run_id: string
  specialist: string
  summary: string
  recommendations: string[]
  citations: string[]
  degraded: boolean
  degradation_reason: string | null
  used_llm: boolean
}

const API_BASE = import.meta.env.VITE_API_BASE_URL ?? 'http://127.0.0.1:8000'

export function AgentPage() {
  const { isDemo } = useAuth()
  const [prompt, setPrompt] = useState('')
  const [requiresApproval, setRequiresApproval] = useState(false)
  const [running, setRunning] = useState(false)
  const [statusMessage, setStatusMessage] = useState('')
  const [error, setError] = useState('')
  const [result, setResult] = useState<AgentResult | null>(null)
  const [approvals, setApprovals] = useState<ApprovalRecord[]>([])
  const [loadingApprovals, setLoadingApprovals] = useState(false)

  const authHeaders = useCallback(
    (): Record<string, string> =>
      isDemo ? { Authorization: 'Bearer demo' } : {},
    [isDemo],
  )

  const loadApprovals = useCallback(async () => {
    setLoadingApprovals(true)
    try {
      const response = await fetch(`${API_BASE}/approvals`, {
        headers: authHeaders(),
      })
      if (!response.ok) {
        throw new Error(`Approvals request failed (${response.status}).`)
      }
      const data = (await response.json()) as ApprovalRecord[]
      setApprovals(data)
    } catch (reason) {
      setError(
        reason instanceof Error ? reason.message : 'Unable to load approvals.',
      )
    } finally {
      setLoadingApprovals(false)
    }
  }, [authHeaders])

  useEffect(() => {
    let active = true
    const headers: Record<string, string> = isDemo
      ? { Authorization: 'Bearer demo' }
      : {}
    fetch(`${API_BASE}/approvals`, { headers })
      .then(async (response) => {
        if (!response.ok) {
          throw new Error(`Approvals request failed (${response.status}).`)
        }
        return (await response.json()) as ApprovalRecord[]
      })
      .then((data) => {
        if (active) setApprovals(data)
      })
      .catch((reason: unknown) => {
        if (active) {
          setError(
            reason instanceof Error ? reason.message : 'Unable to load approvals.',
          )
        }
      })
    return () => {
      active = false
    }
  }, [isDemo])

  async function handleRun(event: FormEvent) {
    event.preventDefault()
    if (!prompt.trim()) return
    setRunning(true)
    setError('')
    setResult(null)
    setStatusMessage('Routing deterministically…')

    try {
      const response = await fetch(`${API_BASE}/agent/run`, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
          ...authHeaders(),
        },
        body: JSON.stringify({
          prompt: prompt.trim(),
          requested_action: 'auto',
          requires_approval: requiresApproval,
        }),
      })
      if (!response.ok) {
        throw new Error(`Agent run failed (${response.status}).`)
      }
      const text = await response.text()
      const blocks = text.split('\n\n')
      for (const block of blocks) {
        const lines = block.split('\n')
        const eventLine = lines.find((line) => line.startsWith('event: '))
        const dataLine = lines.find((line) => line.startsWith('data: '))
        if (!eventLine || !dataLine) continue
        const eventName = eventLine.replace('event: ', '').trim()
        const payload = JSON.parse(dataLine.replace('data: ', '').trim()) as Record<
          string,
          unknown
        >
        if (eventName === 'progress') {
          setStatusMessage(
            `Routed to ${String(payload.specialist ?? 'specialist')}…`,
          )
        } else if (eventName === 'approval_required') {
          setStatusMessage(
            'Paused for human approval. Review the item in the Approvals inbox.',
          )
          await loadApprovals()
        } else if (eventName === 'result') {
          setResult(payload as unknown as AgentResult)
          setStatusMessage('Run completed.')
        }
      }
    } catch (reason) {
      setError(
        reason instanceof Error ? reason.message : 'Agent run could not finish.',
      )
      setStatusMessage('')
    } finally {
      setRunning(false)
    }
  }

  async function handleDecide(
    approvalId: string,
    decision: 'approved' | 'rejected',
  ) {
    setError('')
    try {
      const response = await fetch(`${API_BASE}/approvals/${approvalId}/decide`, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
          ...authHeaders(),
        },
        body: JSON.stringify({ decision }),
      })
      if (!response.ok) {
        throw new Error(`Decision failed (${response.status}).`)
      }
      const data = (await response.json()) as { resumed_summary: string }
      setStatusMessage(data.resumed_summary)
      await loadApprovals()
    } catch (reason) {
      setError(
        reason instanceof Error
          ? reason.message
          : 'Could not record approval decision.',
      )
    }
  }

  return (
    <main className="mx-auto w-full max-w-6xl px-5 py-10 sm:px-8">
      <header className="mb-8">
        <p className="font-mono text-xs uppercase tracking-widest text-signal">
          PlacementIntelligenceAgent · Deterministic-first
        </p>
        <h1 className="mt-2 font-display text-3xl font-semibold text-cream">
          Agent &amp; Approvals Inbox
        </h1>
        <p className="mt-2 max-w-2xl text-sm text-cream/75">
          Routes requests deterministically to specialists before invoking any LLM.
          Mutating actions pause for your explicit approval.
        </p>
      </header>

      <div className="grid gap-8 lg:grid-cols-2">
        <section
          aria-labelledby="agent-run-heading"
          className="border border-cream/15 p-6"
        >
          <h2
            className="font-display text-xl font-semibold text-cream"
            id="agent-run-heading"
          >
            Run specialist
          </h2>
          <form className="mt-4 space-y-4" onSubmit={(e) => void handleRun(e)}>
            <div>
              <label
                className="block text-sm text-cream/85"
                htmlFor="agent-prompt"
              >
                Request
              </label>
              <textarea
                className="mt-2 w-full border border-cream/25 bg-transparent px-3 py-2 text-sm text-cream focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-signal"
                id="agent-prompt"
                onChange={(e) => setPrompt(e.target.value)}
                placeholder="e.g. Give me a hint for this DP drill, or update my weekly plan"
                rows={4}
                value={prompt}
              />
            </div>
            <label className="flex items-center gap-2 text-sm text-cream/80">
              <input
                checked={requiresApproval}
                onChange={(e) => setRequiresApproval(e.target.checked)}
                type="checkbox"
              />
              Pause for human approval before applying
            </label>
            <button
              className="min-h-10 border border-signal bg-signal px-4 text-sm font-medium text-ink hover:opacity-90 disabled:opacity-50"
              disabled={running || !prompt.trim()}
              type="submit"
            >
              {running ? 'Running…' : 'Run agent'}
            </button>
          </form>

          {statusMessage && (
            <p className="mt-4 font-mono text-xs text-signal" role="status">
              {statusMessage}
            </p>
          )}
          {error && (
            <p className="mt-4 text-sm text-red-200" role="alert">
              {error}
            </p>
          )}

          {result && (
            <article className="mt-6 border-t border-cream/15 pt-4">
              <p className="font-mono text-xs uppercase tracking-widest text-cream/65">
                Specialist: {result.specialist} · Thread: {result.thread_id}
              </p>
              {result.degraded && (
                <p className="mt-2 border border-signal/50 px-3 py-2 text-xs text-signal">
                  Deterministic fallback:{' '}
                  {result.degradation_reason ??
                    'LLM unavailable or daily budget reached.'}
                </p>
              )}
              <p className="mt-3 text-sm text-cream">{result.summary}</p>
              <ul className="mt-3 list-disc space-y-1 pl-5 text-sm text-cream/80">
                {result.recommendations.map((item) => (
                  <li key={item}>{item}</li>
                ))}
              </ul>
            </article>
          )}
        </section>

        <section
          aria-labelledby="approvals-heading"
          className="border border-cream/15 p-6"
        >
          <div className="flex items-center justify-between gap-2">
            <h2
              className="font-display text-xl font-semibold text-cream"
              id="approvals-heading"
            >
              Approvals inbox
            </h2>
            <button
              className="min-h-9 border border-cream/25 px-3 text-xs text-cream hover:border-signal"
              onClick={() => void loadApprovals()}
              type="button"
            >
              Refresh
            </button>
          </div>
          {loadingApprovals ? (
            <p className="mt-4 text-sm text-cream/70">Loading approvals…</p>
          ) : approvals.length === 0 ? (
            <p className="mt-4 text-sm text-cream/70">
              No approval requests yet. Mutating agent actions appear here.
            </p>
          ) : (
            <ul className="mt-4 space-y-3">
              {approvals.map((item) => (
                <li
                  className="border border-cream/15 p-4 text-sm"
                  key={item.id}
                >
                  <div className="flex items-center justify-between gap-2">
                    <span className="font-mono text-xs uppercase text-signal">
                      {item.status}
                    </span>
                    <span className="font-mono text-xs text-cream/60">
                      {item.thread_id}
                    </span>
                  </div>
                  <p className="mt-2 text-cream">
                    {item.payload.summary ??
                      `Action proposed by ${item.payload.specialist ?? 'agent'}.`}
                  </p>
                  {item.status === 'pending' && (
                    <div className="mt-3 flex gap-2">
                      <button
                        className="min-h-9 border border-signal bg-signal px-3 text-xs font-medium text-ink"
                        onClick={() => void handleDecide(item.id, 'approved')}
                        type="button"
                      >
                        Approve
                      </button>
                      <button
                        className="min-h-9 border border-cream/30 px-3 text-xs text-cream hover:border-red-300"
                        onClick={() => void handleDecide(item.id, 'rejected')}
                        type="button"
                      >
                        Reject
                      </button>
                    </div>
                  )}
                </li>
              ))}
            </ul>
          )}
        </section>
      </div>
    </main>
  )
}
