import { lazy, Suspense, useCallback, useEffect, useState } from 'react'
import { Link, useParams } from 'react-router-dom'
import { EmptyState } from '../components/EmptyState'
import './PracticeTools.css'
import {
  api,
  type DrillAttempt,
  type DrillExecution,
  type DrillHint,
  type DrillProblem,
  type DrillProblemDetail,
  type DrillSolution,
} from '../lib/api'

const CodeEditor = lazy(() =>
  import('../components/CodeEditor').then((module) => ({
    default: module.CodeEditor,
  })),
)

export function DrillsPage() {
  const { slug } = useParams()
  const [problems, setProblems] = useState<DrillProblem[]>([])
  const [problem, setProblem] = useState<DrillProblemDetail | null>(null)
  const [attempt, setAttempt] = useState<DrillAttempt | null>(null)
  const [code, setCode] = useState('')
  const [result, setResult] = useState<DrillExecution | null>(null)
  const [hints, setHints] = useState<DrillHint[]>([])
  const [solution, setSolution] = useState<DrillSolution | null>(null)
  const [complexity, setComplexity] = useState('')
  const [explanation, setExplanation] = useState('')
  const [timed, setTimed] = useState(false)
  const [sandboxReady, setSandboxReady] = useState(false)
  const [readinessError, setReadinessError] = useState('')
  const [error, setError] = useState('')
  const [message, setMessage] = useState('')
  const [loading, setLoading] = useState(true)
  const [pending, setPending] = useState(false)

  const load = useCallback(async () => {
    setLoading(true)
    setError('')
    try {
      if (!slug) {
        setProblems(await api.listDrills())
        setProblem(null)
        setAttempt(null)
        return
      }
      const [nextProblem, nextAttempt] = await Promise.all([
        api.getDrill(slug),
        api.startDrill(slug),
      ])
      setProblem(nextProblem)
      setAttempt(nextAttempt)
      setCode(nextAttempt.code)
      setResult(null)
      setHints([])
      setSolution(null)
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : 'DSA practice could not be loaded.')
    } finally {
      setLoading(false)
    }
  }, [slug])

  useEffect(() => {
    // oxlint-disable-next-line react/set-state-in-effect -- Load route data after mount or navigation.
    void load()
  }, [load])

  useEffect(() => {
    if (!slug) return
    let active = true
    // oxlint-disable-next-line react/set-state-in-effect -- Read the backend provider gate for this route.
    void api.getProviderReadiness()
      .then((readiness) => {
        if (active) {
          setSandboxReady(readiness.providers.sandbox)
          setReadinessError('')
        }
      })
      .catch((reason: unknown) => {
        if (active) {
          setSandboxReady(false)
          setReadinessError(
            reason instanceof Error ? reason.message : 'Sandbox readiness could not be checked.',
          )
        }
      })
    return () => {
      active = false
    }
  }, [slug])

  async function runCode() {
    if (!slug || !attempt) return
    setPending(true)
    setError('')
    setMessage('')
    setResult(null)
    try {
      const nextResult = await api.runDrill(slug, { attempt_id: attempt.attempt_id, code })
      setResult(nextResult)
      setMessage(
        `Visible tests: ${nextResult.passed_count} of ${nextResult.total} passed.${
          nextResult.passed
            ? ' This run does not create demonstrated-skill evidence.'
            : ''
        }`,
      )
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : 'The code could not be run.')
    } finally {
      setPending(false)
    }
  }

  async function submitCode() {
    if (!slug || !attempt) return
    setPending(true)
    setError('')
    setMessage('')
    setResult(null)
    try {
      const nextResult = await api.submitDrill(
        slug,
        {
          attempt_id: attempt.attempt_id,
          code,
          timed,
          complexity_claim: complexity,
          explanation,
        },
        window.crypto.randomUUID(),
      )
      setResult(nextResult)
      setMessage(
        nextResult.evidence_created
          ? `Judged pass recorded evidence for ${nextResult.evidence_skills.join(', ')}.`
          : nextResult.passed
            ? 'Judged pass completed; no new evidence event was added.'
            : `Judged result: ${nextResult.passed_count} of ${nextResult.total} tests passed.`,
      )
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : 'The submission could not be judged.')
    } finally {
      setPending(false)
    }
  }

  async function revealNextHint() {
    if (!slug || !attempt) return
    setPending(true)
    setError('')
    try {
      const nextHint = await api.getDrillHint(slug, attempt.attempt_id)
      setHints((current) => [...current, nextHint])
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : 'A hint could not be loaded.')
    } finally {
      setPending(false)
    }
  }

  async function revealSolution() {
    if (!slug || !attempt) return
    setPending(true)
    setError('')
    try {
      setSolution(await api.getDrillSolution(slug, attempt.attempt_id))
      setAttempt((current) => current ? { ...current, solution_viewed: true } : current)
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : 'The solution could not be loaded.')
    } finally {
      setPending(false)
    }
  }

  async function newAttempt() {
    if (!slug) return
    setPending(true)
    setError('')
    try {
      const nextAttempt = await api.startDrill(slug)
      setAttempt(nextAttempt)
      setCode(nextAttempt.code)
      setResult(null)
      setHints([])
      setSolution(null)
      setComplexity('')
      setExplanation('')
      setTimed(false)
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : 'A new attempt could not be started.')
    } finally {
      setPending(false)
    }
  }

  if (loading) {
    return (
      <main
        className="mx-auto grid min-h-[calc(100svh-4rem)] max-w-6xl place-items-center px-6"
        aria-busy="true"
      >
        <p className="font-mono text-sm text-cream/70">Loading DSA practice…</p>
      </main>
    )
  }

  if (!slug) {
    return (
      <main className="mx-auto w-full max-w-6xl px-5 py-10 sm:px-8">
        <header className="max-w-3xl">
          <p className="font-mono text-xs uppercase tracking-[0.18em] text-signal">
            Authored practice bank
          </p>
          <h1 className="mt-2 font-display text-4xl font-semibold text-cream">DSA drills</h1>
          <p className="mt-3 text-sm leading-relaxed text-cream/60">
            Each authored problem includes visible and hidden tests. Only a judged pass can add
            demonstrated-skill evidence; a visible-test run is practice only.
          </p>
        </header>
        {error ? (
          <div className="mt-7" role="alert">
            <EmptyState title="The problem bank could not be loaded">
              <p>{error}</p>
              <button className="mt-3 text-signal underline" onClick={() => void load()} type="button">
                Try again
              </button>
            </EmptyState>
          </div>
        ) : problems.length === 0 ? (
          <div className="mt-7">
            <EmptyState title="No authored problems are available">
              The problem bank has no records yet. No sample or external problem data is shown as real.
            </EmptyState>
          </div>
        ) : (
          <ol className="mt-8 divide-y divide-cream/10 border-y border-cream/15">
            {problems.map((item, index) => (
              <li className="flex items-start gap-4 py-4 sm:items-center" key={item.slug}>
                <span className="pt-1 font-mono text-xs text-signal sm:pt-0">
                  {String(index + 1).padStart(2, '0')}
                </span>
                <div className="min-w-0 flex-1">
                  <Link
                    className="font-medium text-cream underline decoration-cream/25 underline-offset-4 hover:decoration-signal"
                    to={`/app/dsa/${encodeURIComponent(item.slug)}`}
                  >
                    {item.title}
                  </Link>
                  <p className="mt-1 text-xs text-cream/50">{item.tags.join(' · ')}</p>
                </div>
                <span className="font-mono text-xs uppercase text-cream/60">{item.difficulty}</span>
              </li>
            ))}
          </ol>
        )}
      </main>
    )
  }

  return (
    <main className="mx-auto w-full max-w-6xl px-5 py-8 sm:px-8">
      <Link className="text-sm text-signal underline" to="/app/dsa">
        Back to problem bank
      </Link>
      {error && (
        <p className="mt-5 border border-red-300/50 p-4 text-sm text-red-100" role="alert">
          {error}
        </p>
      )}
      {message && (
        <p className="mt-5 border border-signal/40 p-4 text-sm text-cream" role="status">
          {message}
        </p>
      )}
      {readinessError ? (
        <p className="mt-5 border border-cream/20 p-4 text-sm text-cream/70" role="status">
          Sandbox availability could not be verified. Execution remains disabled. {readinessError}
        </p>
      ) : !sandboxReady ? (
        <p className="mt-5 border border-cream/20 p-4 text-sm text-cream/70" role="status">
          Remote sandbox execution is not configured. Code will not run on the API server. Configure
          Modal or E2B to enable run and submit.
        </p>
      ) : null}
      {!problem ? (
        <div className="mt-7" role="alert">
          <EmptyState title="Problem could not be loaded">{error || 'No problem data is available.'}</EmptyState>
        </div>
      ) : (
        <>
          <header className="mt-6 max-w-3xl">
            <p className="font-mono text-xs uppercase tracking-[0.18em] text-signal">
              {problem.difficulty} · {problem.tags.join(' / ')}
            </p>
            <h1 className="mt-2 font-display text-4xl font-semibold text-cream">{problem.title}</h1>
            <p className="mt-4 whitespace-pre-wrap text-sm leading-relaxed text-cream/75">
              {problem.prompt_md}
            </p>
          </header>

          <div className="mt-7 grid gap-8 xl:grid-cols-[minmax(0,1.5fr)_minmax(18rem,0.8fr)]">
            <section aria-labelledby="editor-heading">
              <div className="mb-3 flex flex-wrap items-end justify-between gap-3">
                <div>
                  <p className="font-mono text-xs uppercase tracking-widest text-cream/50">Python 3</p>
                  <h2 className="mt-1 font-display text-2xl font-semibold text-cream" id="editor-heading">
                    Your solution
                  </h2>
                </div>
                <span className="font-mono text-xs text-cream/45">Attempt {attempt?.attempt_id.slice(0, 8)}</span>
              </div>
              <div className="overflow-hidden border border-cream/20">
                <Suspense
                  fallback={
                    <div className="grid min-h-96 place-items-center" aria-busy="true">
                      <p className="font-mono text-xs text-cream/50">Loading Python editor…</p>
                    </div>
                  }
                >
                  <CodeEditor
                    disabled={pending}
                    onChange={(value) => {
                      setCode(value)
                      setResult(null)
                    }}
                    value={code}
                  />
                </Suspense>
              </div>
              <div className="mt-4 flex flex-wrap gap-3">
                <button
                  className="secondary-button"
                  disabled={pending || !sandboxReady || !attempt}
                  onClick={() => void runCode()}
                  type="button"
                >
                  {pending ? 'Working…' : 'Run visible tests'}
                </button>
                <button
                  className="primary-button"
                  disabled={pending || !sandboxReady || !attempt}
                  onClick={() => void submitCode()}
                  type="button"
                >
                  Submit for judging
                </button>
                <button
                  className="text-sm text-cream/65 underline"
                  disabled={pending}
                  onClick={() => void newAttempt()}
                  type="button"
                >
                  Start new attempt
                </button>
              </div>
              <label className="mt-5 flex items-center gap-2 text-sm text-cream/70">
                <input
                  checked={timed}
                  onChange={(event) => setTimed(event.target.checked)}
                  type="checkbox"
                />
                I completed this attempt under timed conditions
              </label>
              <label className="form-label mt-4 block">
                Complexity self-report (optional)
                <input
                  className="min-h-11 w-full border border-cream/20 bg-charcoal px-3 text-cream"
                  maxLength={80}
                  onChange={(event) => setComplexity(event.target.value)}
                  value={complexity}
                />
              </label>
              <label className="form-label mt-4 block">
                Explain your approach (optional)
                <textarea
                  className="min-h-24 w-full border border-cream/20 bg-charcoal px-3 py-2 text-cream"
                  maxLength={4_000}
                  onChange={(event) => setExplanation(event.target.value)}
                  value={explanation}
                />
              </label>

              {result && (
                <section className="mt-6 border border-cream/15 p-4" aria-labelledby="result-heading">
                  <div className="flex flex-wrap items-center justify-between gap-3">
                    <h2 className="font-semibold text-cream" id="result-heading">
                      {result.judged ? 'Judged result' : 'Visible test run'}
                    </h2>
                    <span className={result.passed ? 'text-signal' : 'text-cream/65'}>
                      {result.passed_count}/{result.total} passed · {result.duration_ms} ms
                    </span>
                  </div>
                  {result.output && (
                    <pre className="mt-3 max-h-40 overflow-auto whitespace-pre-wrap text-xs text-cream/65">
                      {result.output}
                    </pre>
                  )}
                  {result.cases.length > 0 && (
                    <ol className="mt-3 divide-y divide-cream/10">
                      {result.cases.map((testCase, index) => (
                        <li className="py-2 text-xs" key={index}>
                          <span className={testCase.passed ? 'text-signal' : 'text-cream/70'}>
                            Case {index + 1}: {testCase.passed ? 'passed' : 'failed'}
                          </span>
                          {testCase.actual && <span className="ml-2 text-cream/50">{testCase.actual}</span>}
                          {testCase.error && <span className="ml-2 text-cream/50">{testCase.error}</span>}
                        </li>
                      ))}
                    </ol>
                  )}
                </section>
              )}
            </section>

            <aside className="space-y-6">
              <section className="border border-cream/15 p-4" aria-labelledby="visible-tests-heading">
                <h2 className="font-display text-xl font-semibold text-cream" id="visible-tests-heading">
                  Visible examples
                </h2>
                <ol className="mt-3 space-y-3">
                  {problem.visible_tests.map((testCase, index) => (
                    <li className="border-t border-cream/10 pt-3" key={index}>
                      <p className="font-mono text-xs uppercase text-cream/45">Example {index + 1}</p>
                      <pre className="mt-2 whitespace-pre-wrap break-words text-xs text-cream/75">
                        Input: {JSON.stringify(testCase.input)}
                        {'\n'}Expected: {JSON.stringify(testCase.expected)}
                      </pre>
                    </li>
                  ))}
                </ol>
              </section>

              <section className="border border-cream/15 p-4" aria-labelledby="hints-heading">
                <div className="flex items-center justify-between gap-3">
                  <h2 className="font-display text-xl font-semibold text-cream" id="hints-heading">
                    Hint ladder
                  </h2>
                  <button
                    className="text-sm text-signal underline"
                    disabled={pending || !attempt}
                    onClick={() => void revealNextHint()}
                    type="button"
                  >
                    Reveal next
                  </button>
                </div>
                {hints.length === 0 ? (
                  <p className="mt-3 text-sm text-cream/55">Hints are revealed one at a time and affect evidence weight.</p>
                ) : (
                  <ol className="mt-3 space-y-3">
                    {hints.map((hint) => (
                      <li className="border-l-2 border-signal pl-3 text-sm text-cream/75" key={hint.index}>
                        <span className="mr-2 font-mono text-xs text-signal">{hint.index}</span>
                        {hint.hint}
                      </li>
                    ))}
                  </ol>
                )}
              </section>

              <section className="border border-cream/15 p-4" aria-labelledby="solution-heading">
                <h2 className="font-display text-xl font-semibold text-cream" id="solution-heading">
                  Editorial solution
                </h2>
                {!solution ? (
                  <>
                    <p className="mt-2 text-sm text-cream/55">
                      Available after your first run or submission. Viewing it is recorded and lowers later evidence weight.
                    </p>
                    <button
                      className="secondary-button mt-4"
                      disabled={pending || !result || !attempt}
                      onClick={() => void revealSolution()}
                      type="button"
                    >
                      View solution
                    </button>
                  </>
                ) : (
                  <>
                    <p className="mt-3 whitespace-pre-wrap text-sm leading-relaxed text-cream/75">
                      {solution.solution_md}
                    </p>
                    <p className="mt-3 text-xs text-signal">{solution.integrity_note}</p>
                  </>
                )}
              </section>
            </aside>
          </div>
        </>
      )}
    </main>
  )
}
