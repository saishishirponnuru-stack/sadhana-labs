import { useCallback, useEffect, useState } from 'react'
import { EmptyState } from '../components/EmptyState'
import {
  api,
  type GitHubConnectionStatus,
  type GitHubIndexJob,
  type GitHubRepository,
  type GitHubSearchResult,
  type ProviderReadiness,
} from '../lib/api'
import './Projects.css'

function citationUrl(result: GitHubSearchResult): string | null {
  if (!result.commit_sha) return null
  const filePath = result.path.split('/').map(encodeURIComponent).join('/')
  return `https://github.com/${encodeURIComponent(result.owner)}/${encodeURIComponent(result.name)}/blob/${encodeURIComponent(result.commit_sha)}/${filePath}#L${result.start_line}-L${result.end_line}`
}

export function ProjectsPage() {
  const [status, setStatus] = useState<GitHubConnectionStatus | null>(null)
  const [readiness, setReadiness] = useState<ProviderReadiness | null>(null)
  const [available, setAvailable] = useState<GitHubRepository[]>([])
  const [selectedRepo, setSelectedRepo] = useState('')
  const [token, setToken] = useState('')
  const [expiresOn, setExpiresOn] = useState('')
  const [query, setQuery] = useState('')
  const [results, setResults] = useState<GitHubSearchResult[]>([])
  const [job, setJob] = useState<GitHubIndexJob | null>(null)
  const [consent, setConsent] = useState(false)
  const [confirmingDelete, setConfirmingDelete] = useState('')
  const [confirmingDisconnect, setConfirmingDisconnect] = useState(false)
  const [error, setError] = useState('')
  const [message, setMessage] = useState('')
  const [loading, setLoading] = useState(true)
  const [pending, setPending] = useState(false)

  const refresh = useCallback(async () => {
    setError('')
    try {
      const [nextStatus, nextReadiness] = await Promise.all([
        api.getGitHubStatus(),
        api.getProviderReadiness(),
      ])
      setStatus(nextStatus)
      setReadiness(nextReadiness)
      setSelectedRepo((current) =>
        current && nextStatus.repositories.some((repo) => repo.id === current)
          ? current
          : nextStatus.repositories[0]?.id ?? '',
      )
      if (nextStatus.connected) {
        try {
          setAvailable(await api.listAvailableGitHubRepositories())
        } catch (reason) {
          setAvailable([])
          throw reason
        }
      } else {
        setAvailable([])
      }
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : 'GitHub project status could not be loaded.')
    } finally {
      setLoading(false)
    }
  }, [])

  useEffect(() => {
    // oxlint-disable-next-line react/set-state-in-effect -- Load server-backed connection state.
    void refresh()
  }, [refresh])

  useEffect(() => {
    if (!job || !['queued', 'running'].includes(job.status)) return
    const timer = window.setInterval(() => {
      void api.getGitHubIndexJob(job.id).then((nextJob) => {
        setJob(nextJob)
        if (nextJob.status === 'completed') {
          setMessage(
            `Index complete: ${nextJob.stats.files_indexed ?? 0} files, ${
              nextJob.stats.chunks_indexed ?? 0
            } chunks. Excluded files are not retained.`,
          )
          void refresh()
        } else if (nextJob.status === 'failed') {
          setError(`Indexing failed: ${nextJob.error ?? 'The provider could not complete the job.'}`)
        }
      }).catch((reason: unknown) => {
        setError(reason instanceof Error ? reason.message : 'Index status could not be refreshed.')
      })
    }, 1800)
    return () => window.clearInterval(timer)
  }, [job, refresh])

  async function connect() {
    if (!expiresOn) return
    setPending(true)
    setError('')
    setMessage('')
    try {
      const expiry = new Date(`${expiresOn}T23:59:59.000Z`).toISOString()
      const connected = await api.connectGitHub(token, expiry)
      setToken('')
      setMessage(`Connected ${connected.login}. ${connected.note}`)
      await refresh()
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : 'GitHub could not be connected.')
    } finally {
      setPending(false)
    }
  }

  async function chooseRepository(repo: GitHubRepository) {
    setPending(true)
    setError('')
    try {
      const selected = await api.selectGitHubRepository(repo.owner, repo.name)
      setStatus((current) => current
        ? {
            ...current,
            repositories: [
              ...current.repositories.filter((item) => item.id !== selected.id),
              selected,
            ],
          }
        : current)
      setSelectedRepo(selected.id)
      setMessage(`${repo.owner}/${repo.name} is selected for optional read-only indexing.`)
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : 'The repository could not be selected.')
    } finally {
      setPending(false)
    }
  }

  async function indexRepository() {
    if (!selectedRepo) return
    setPending(true)
    setError('')
    setMessage('')
    try {
      const nextJob = await api.indexGitHubRepository(selectedRepo, consent)
      setJob(nextJob)
      setMessage('Indexing was queued. Only the selected repository will be read.')
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : 'The repository could not be indexed.')
    } finally {
      setPending(false)
    }
  }

  async function search() {
    setPending(true)
    setError('')
    setMessage('')
    setResults([])
    try {
      const response = await api.searchGitHub(query, selectedRepo || null, consent)
      setResults(response.results)
      setMessage(response.note)
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : 'Repository search could not run.')
    } finally {
      setPending(false)
    }
  }

  async function removeRepository(repoId: string) {
    setPending(true)
    setError('')
    try {
      await api.deleteGitHubRepository(repoId)
      setMessage('The selected repository and its indexed chunks were deleted.')
      await refresh()
      setResults([])
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : 'The repository could not be deleted.')
    } finally {
      setPending(false)
    }
  }

  async function disconnect() {
    setPending(true)
    setError('')
    try {
      const response = await api.disconnectGitHub()
      setMessage(response.message)
      setJob(null)
      setResults([])
      setConfirmingDisconnect(false)
      await refresh()
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : 'GitHub could not be disconnected.')
    } finally {
      setPending(false)
    }
  }

  if (loading) {
    return (
      <main className="projects-page" aria-busy="true">
        <p className="font-mono text-sm text-cream/70">Loading repository status…</p>
      </main>
    )
  }

  return (
    <main className="projects-page">
      <header className="projects-intro">
        <p className="font-mono text-xs uppercase tracking-[0.18em] text-signal">
          Source-grounded practice
        </p>
        <h1 className="mt-2 font-display text-4xl font-semibold text-cream">Project defense</h1>
        <p className="mt-3 max-w-2xl text-sm leading-relaxed text-cream/65">
          Select a repository you own or are authorized to access. Search results cite the exact
          indexed commit and file lines; unsupported claims are not inferred.
        </p>
      </header>

      {error && <p className="projects-message projects-error" role="alert">{error}</p>}
      {message && <p className="projects-message" role="status">{message}</p>}

      {!readiness?.providers.github_connect && (
        <p className="projects-notice" role="note">
          GitHub token encryption is not configured. Set <code>TOKEN_ENCRYPTION_KEY</code> on the
          backend before connecting a token. No account or repository data is simulated here.
        </p>
      )}
      {!readiness?.providers.embeddings && (
        <p className="projects-notice" role="note">
          Repository indexing and semantic search need <code>GEMINI_API_KEY</code> and
          <code> GEMINI_EMBEDDING_MODEL</code>. No fake embeddings are generated.
        </p>
      )}

      {!status?.connected ? (
        <section className="projects-section" aria-labelledby="connect-github-heading">
          <div className="projects-section-heading">
            <p className="font-mono text-xs uppercase tracking-widest text-signal">Read-only access</p>
            <h2 id="connect-github-heading" className="font-display text-2xl text-cream">
              Connect a fine-grained token
            </h2>
          </div>
          <p className="max-w-2xl text-sm leading-relaxed text-cream/60">
            Use a fine-grained GitHub token restricted to chosen repositories with read-only
            Contents and Metadata permissions. The token is encrypted before storage and is never
            returned to the browser. The expiry date below is your declaration; GitHub checks access.
          </p>
          <form
            className="projects-connect-form"
            onSubmit={(event) => {
              event.preventDefault()
              void connect()
            }}
          >
            <label className="projects-field">
              <span>Fine-grained GitHub token</span>
              <input
                autoComplete="new-password"
                disabled={!readiness?.providers.github_connect || pending}
                onChange={(event) => setToken(event.target.value)}
                required
                type="password"
                value={token}
              />
            </label>
            <label className="projects-field">
              <span>Token expiry date</span>
              <input
                disabled={!readiness?.providers.github_connect || pending}
                onChange={(event) => setExpiresOn(event.target.value)}
                required
                type="date"
                value={expiresOn}
              />
            </label>
            <button
              className="projects-action"
              disabled={!readiness?.providers.github_connect || pending || !token || !expiresOn}
              type="submit"
            >
              {pending ? 'Connecting…' : 'Connect GitHub'}
            </button>
          </form>
        </section>
      ) : (
        <>
          <section className="projects-section" aria-labelledby="repositories-heading">
            <div className="projects-section-heading">
              <p className="font-mono text-xs uppercase tracking-widest text-signal">
                Token connected · expires {status.expires_at?.slice(0, 10) ?? 'unknown'}
              </p>
              <h2 id="repositories-heading" className="font-display text-2xl text-cream">
                Choose the evidence source
              </h2>
            </div>
            {available.length === 0 ? (
              <EmptyState title="No repositories are available">
                GitHub returned no repositories for this token. Check its selected-repository
                access; no sample repository is substituted.
              </EmptyState>
            ) : (
              <ul className="projects-repository-list">
                {available.map((repo) => {
                  const selected = status.repositories.some(
                    (item) => item.owner === repo.owner && item.name === repo.name,
                  )
                  return (
                    <li key={`${repo.owner}/${repo.name}`}>
                      <div>
                        <p className="text-sm font-medium text-cream">
                          {repo.owner}/{repo.name}
                        </p>
                        <p className="mt-1 font-mono text-xs text-cream/50">
                          {repo.private ? 'Private' : 'Public'} · {repo.default_branch ?? 'no default branch'}
                        </p>
                      </div>
                      <button
                        className="projects-small-action"
                        disabled={pending || selected}
                        onClick={() => void chooseRepository(repo)}
                        type="button"
                      >
                        {selected ? 'Selected' : 'Select'}
                      </button>
                    </li>
                  )
                })}
              </ul>
            )}
          </section>

          <section className="projects-section" aria-labelledby="index-heading">
            <div className="projects-section-heading">
              <p className="font-mono text-xs uppercase tracking-widest text-signal">
                Explicit external-processing approval
              </p>
              <h2 id="index-heading" className="font-display text-2xl text-cream">
                Index and search
              </h2>
            </div>
            <label className="projects-consent">
              <input
                checked={consent}
                onChange={(event) => setConsent(event.target.checked)}
                type="checkbox"
              />
              <span>
                I authorize selected repository text to be sent to the configured Gemini embedding
                endpoint for indexing. Search queries are also sent for embedding. Detected secrets,
                binary files, vendored folders, and files over the indexing limits are excluded.
              </span>
            </label>
            <div className="projects-controls">
              <label className="projects-field">
                <span>Selected repository</span>
                <select
                  onChange={(event) => setSelectedRepo(event.target.value)}
                  value={selectedRepo}
                >
                  {status.repositories.map((repo) => (
                    <option key={repo.id} value={repo.id}>
                      {repo.owner}/{repo.name} · {repo.status}
                    </option>
                  ))}
                </select>
              </label>
              <button
                className="projects-action"
                disabled={
                  !selectedRepo || !consent || !readiness?.providers.embeddings || pending
                }
                onClick={() => void indexRepository()}
                type="button"
              >
                Index selected repository
              </button>
              <button
                className="projects-small-action projects-danger"
                disabled={!selectedRepo || pending}
                onClick={() => setConfirmingDelete(selectedRepo)}
                type="button"
              >
                Delete indexed repository
              </button>
            </div>
            {confirmingDelete === selectedRepo && selectedRepo && (
              <div className="projects-confirmation" role="group" aria-label="Confirm repository deletion">
                <p>This deletes the selected repository metadata and all indexed chunks.</p>
                <button
                  className="projects-small-action projects-danger"
                  disabled={pending}
                  onClick={() => void removeRepository(selectedRepo)}
                  type="button"
                >
                  Confirm repository purge
                </button>
                <button
                  className="projects-small-action"
                  onClick={() => setConfirmingDelete('')}
                  type="button"
                >
                  Cancel
                </button>
              </div>
            )}
            {job && (
              <p className="mt-4 font-mono text-xs text-cream/60" role="status">
                Latest index job: {job.status}
              </p>
            )}
            {status.repositories.length === 0 && (
              <EmptyState title="No repository selected">
                Choose a repository above before starting an index. Nothing is indexed by default.
              </EmptyState>
            )}
            <form
              className="projects-search-form"
              onSubmit={(event) => {
                event.preventDefault()
                void search()
              }}
            >
              <label className="projects-field">
                <span>Search indexed source</span>
                <input
                  maxLength={500}
                  minLength={3}
                  onChange={(event) => setQuery(event.target.value)}
                  placeholder="Ask about an implementation detail"
                  value={query}
                />
              </label>
              <button
                className="projects-action"
                disabled={!query.trim() || !consent || !readiness?.providers.embeddings || pending}
                type="submit"
              >
                Search with citations
              </button>
            </form>
            {results.length > 0 && (
              <ol className="projects-results">
                {results.map((result) => {
                  const url = citationUrl(result)
                  return (
                    <li key={result.chunk_id}>
                      <div className="flex flex-wrap items-baseline justify-between gap-2">
                        <p className="font-mono text-xs text-signal">
                          {result.owner}/{result.name} · {result.path}:{result.start_line}–{result.end_line}
                        </p>
                        {url && (
                          <a
                            className="text-xs text-cream/65 underline underline-offset-4 hover:text-signal"
                            href={url}
                            rel="noreferrer"
                            target="_blank"
                          >
                            View cited commit
                          </a>
                        )}
                      </div>
                      <pre className="mt-3 overflow-x-auto whitespace-pre-wrap text-xs leading-relaxed text-cream/80">
                        {result.content}
                      </pre>
                    </li>
                  )
                })}
              </ol>
            )}
          </section>

          <button
            className="projects-disconnect"
            disabled={pending}
            onClick={() => setConfirmingDisconnect(true)}
            type="button"
          >
            Disconnect and purge indexed source
          </button>
          {confirmingDisconnect && (
            <div className="projects-confirmation" role="group" aria-label="Confirm GitHub disconnection">
              <p>
                This removes the encrypted token and all selected repository indexes. It does not
                revoke the token in GitHub.
              </p>
              <button
                className="projects-small-action projects-danger"
                disabled={pending}
                onClick={() => void disconnect()}
                type="button"
              >
                Confirm disconnect and purge
              </button>
              <button
                className="projects-small-action"
                onClick={() => setConfirmingDisconnect(false)}
                type="button"
              >
                Cancel
              </button>
            </div>
          )}
        </>
      )}
    </main>
  )
}
