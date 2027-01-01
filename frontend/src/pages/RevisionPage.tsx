import { useCallback, useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { EmptyState } from '../components/EmptyState'
import './PracticeTools.css'
import { api, type RevisionCard, type RevisionReview } from '../lib/api'

const ratings: RevisionReview['rating'][] = ['Again', 'Hard', 'Good', 'Easy']

export function RevisionPage() {
  const [cards, setCards] = useState<RevisionCard[]>([])
  const [error, setError] = useState('')
  const [message, setMessage] = useState('')
  const [loading, setLoading] = useState(true)
  const [pendingCard, setPendingCard] = useState<string | null>(null)

  const load = useCallback(async () => {
    setError('')
    setCards(await api.listDueRevisions())
  }, [])

  useEffect(() => {
    // oxlint-disable-next-line react/set-state-in-effect -- Load the due review queue after mount.
    void load()
      .catch((reason: unknown) => {
        setError(reason instanceof Error ? reason.message : 'The revision queue could not be loaded.')
      })
      .finally(() => setLoading(false))
  }, [load])

  async function review(card: RevisionCard, rating: RevisionReview['rating']) {
    setPendingCard(card.id)
    setError('')
    setMessage('')
    try {
      const result = await api.reviewRevision(card.id, rating)
      setCards((current) => current.filter((item) => item.id !== card.id))
      setMessage(
        `${rating} recorded. Next review: ${new Date(result.due_at).toLocaleString()}.`,
      )
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : 'The review could not be recorded.')
    } finally {
      setPendingCard(null)
    }
  }

  if (loading) {
    return (
      <main
        className="mx-auto grid min-h-[calc(100svh-4rem)] max-w-5xl place-items-center px-6"
        aria-busy="true"
      >
        <p className="font-mono text-sm text-cream/70">Loading spaced revisions…</p>
      </main>
    )
  }

  return (
    <main className="mx-auto w-full max-w-5xl px-5 py-10 sm:px-8">
      <header className="max-w-3xl">
        <p className="font-mono text-xs uppercase tracking-[0.18em] text-signal">
          Retrieval practice
        </p>
        <h1 className="mt-2 font-display text-4xl font-semibold text-cream">Revision queue</h1>
        <p className="mt-3 text-sm leading-relaxed text-cream/60">
          Review ratings schedule the next due time with FSRS. Ratings are self-reported recall, not
          new coding evidence.
        </p>
      </header>

      {error && (
        <div className="mt-7" role="alert">
          <EmptyState title="The revision queue could not be loaded">
            <p>{error}</p>
            <button className="mt-3 text-signal underline" onClick={() => void load()} type="button">
              Try again
            </button>
          </EmptyState>
        </div>
      )}
      {message && (
        <p className="mt-6 border border-signal/40 p-4 text-sm text-cream" role="status">
          {message}
        </p>
      )}
      {!error && cards.length === 0 ? (
        <div className="mt-7">
          <EmptyState title="No revision cards are due">
            A card appears after a judged DSA pass or another eligible activity. No synthetic review
            items are added.
          </EmptyState>
        </div>
      ) : (
        <ol className="mt-8 divide-y divide-cream/10 border-y border-cream/15">
          {cards.map((card, index) => (
            <li className="py-5" key={card.id}>
              <div className="flex flex-wrap items-baseline justify-between gap-3">
                <div>
                  <p className="font-mono text-xs uppercase tracking-widest text-signal">
                    Due {new Date(card.due_at).toLocaleString()}
                  </p>
                  <h2 className="mt-1 font-display text-2xl font-semibold text-cream">
                    {card.problem_title ?? `Review ${card.skill_name ?? 'skill'}`}
                  </h2>
                  {card.difficulty && (
                    <p className="mt-1 text-xs uppercase text-cream/50">{card.difficulty} · problem review</p>
                  )}
                  {card.problem_slug && (
                    <Link
                      className="mt-2 inline-block text-sm text-signal underline"
                      to={`/app/dsa/${encodeURIComponent(card.problem_slug)}`}
                    >
                      Reopen the authored drill
                    </Link>
                  )}
                </div>
                <span className="font-mono text-xs text-cream/40">
                  {String(index + 1).padStart(2, '0')}
                </span>
              </div>
              <div className="mt-4 flex flex-wrap gap-2" aria-label="Recall rating">
                {ratings.map((rating) => (
                  <button
                    className="secondary-button"
                    disabled={pendingCard !== null}
                    key={rating}
                    onClick={() => void review(card, rating)}
                    type="button"
                  >
                    {pendingCard === card.id ? 'Saving…' : rating}
                  </button>
                ))}
              </div>
            </li>
          ))}
        </ol>
      )}
    </main>
  )
}
