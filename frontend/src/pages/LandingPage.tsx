import { Component, lazy, Suspense, useCallback, useEffect, useState } from 'react'
import type { ErrorInfo, ReactNode } from 'react'
import { prefersStaticExperience } from '../landing/landingPreferences'
import type { NodeKind } from '../landing/PracticeLoopScene'

const PracticeLoopCanvas = lazy(() =>
  import('../landing/PracticeLoopCanvas').then((module) => ({
    default: module.PracticeLoopCanvas,
  })),
)
const LandingMotion = lazy(() =>
  import('../landing/LandingMotionController').then((module) => ({
    default: module.LandingMotion,
  })),
)

const stages = [
  { id: 'claim', label: 'Claim', title: 'A claim is a starting point.', text: 'Self-assessment is useful context, but it is never evidence of demonstrated skill.' },
  { id: 'prove', label: 'Prove', title: 'Practice leaves a signal.', text: 'Completed, judged practice can create traceable evidence. Missing evidence stays unassessed.' },
  { id: 'defend', label: 'Defend', title: 'Know the work you built.', text: 'Project conversations should be grounded in real code and documentation, or clearly say when the source is missing.' },
  { id: 'plan', label: 'Plan', title: 'Choose the next useful step.', text: 'Evidence, revision state, available time, and deadlines you supply shape a deterministic daily plan.' },
  { id: 'place', label: 'Place', title: 'Prepare with intention.', text: 'Sadhana Labs supports preparation. It does not promise interviews, offers, or placement outcomes.' },
] as const

type StageId = (typeof stages)[number]['id']

class SceneErrorBoundary extends Component<
  { children: ReactNode; fallback: ReactNode },
  { failed: boolean }
> {
  state = { failed: false }

  static getDerivedStateFromError(): { failed: boolean } {
    return { failed: true }
  }

  componentDidCatch(error: Error, _info: ErrorInfo): void {
    console.error('Practice Loop 3D failed; using its static fallback.', error)
  }

  render() {
    return this.state.failed ? this.props.fallback : this.props.children
  }
}

function supportsWebGL(): boolean {
  if (new URLSearchParams(window.location.search).has('static')) return false
  try {
    const canvas = document.createElement('canvas')
    const context =
      canvas.getContext('webgl2', { failIfMajorPerformanceCaveat: true }) ??
      canvas.getContext('webgl', { failIfMajorPerformanceCaveat: true })
    if (!context) return false
    context.getExtension('WEBGL_lose_context')?.loseContext()
    return true
  } catch {
    return false
  }
}

function shouldUseScene(): boolean {
  return !prefersStaticExperience() && window.innerWidth > 760 && supportsWebGL()
}

function StaticLoop() {
  return (
    <figure className="loop-poster">
      <img
        alt="Illustrative Practice Loop: hollow cream claimed-skill nodes and solid green evidence nodes around a continuous ring. No user data."
        height="680"
        src="/practice-loop.svg"
        width="1000"
      />
      <figcaption>Illustrative model · no user data or measured results</figcaption>
    </figure>
  )
}

export function LandingPage() {
  const [sceneEnabled, setSceneEnabled] = useState(false)
  const [sceneReady, setSceneReady] = useState(false)
  const [hasSceneError, setHasSceneError] = useState(false)
  const [motionEnabled, setMotionEnabled] = useState(false)
  const [activeStage, setActiveStage] = useState<StageId>('claim')
  const [selectedNode, setSelectedNode] = useState<NodeKind | null>(null)
  const onStageChange = useCallback((stage: StageId) => setActiveStage(stage), [])
  const debug = new URLSearchParams(window.location.search).get('debug') === 'motion'

  useEffect(() => {
    const update = () => {
      setMotionEnabled(
        !prefersStaticExperience() && typeof ResizeObserver !== 'undefined',
      )
      setSceneEnabled(shouldUseScene())
    }
    update()
    window.addEventListener('resize', update)
    return () => window.removeEventListener('resize', update)
  }, [])

  const staticFallback = <StaticLoop />

  return (
    <main className="landing-page">
      {motionEnabled && (
        <Suspense fallback={null}>
          <LandingMotion onStageChange={onStageChange} />
        </Suspense>
      )}
      <header className="landing-header">
        <a className="landing-brand" href="/" aria-label="Sadhana Labs home">Sadhana Labs</a>
        <nav aria-label="Main navigation">
          <a href="#claim">The Practice Loop</a>
          <a className="landing-login" href="/login">Sign in</a>
        </nav>
      </header>

      <div className="landing-grid">
        <aside className="landing-visual" aria-label="Practice Loop visual and controls">
          <div className="landing-visual-top">
            <p className="eyebrow">The Practice Loop</p>
            <span className="current-stage" aria-live="polite">{activeStage}</span>
          </div>
          {sceneEnabled && !hasSceneError ? (
            <div className={`scene-holder${sceneReady ? ' is-ready' : ''}`}>
              <img
                alt=""
                aria-hidden="true"
                className="scene-poster"
                height="680"
                src="/practice-loop.svg"
                width="1000"
              />
              <SceneErrorBoundary
                fallback={staticFallback}
                key="practice-loop-scene"
              >
                <Suspense fallback={null}>
                  <PracticeLoopCanvas
                    debug={debug}
                    onNodeSelect={(kind) => setSelectedNode(kind)}
                    onReady={() => setSceneReady(true)}
                    onFailure={() => setHasSceneError(true)}
                  />
                </Suspense>
              </SceneErrorBoundary>
            </div>
          ) : (
            staticFallback
          )}

          <div className="node-legend" aria-label="Skill state legend">
            <button onClick={() => setSelectedNode('claimed')} type="button">
              <span className="node-key node-key-claimed" aria-hidden="true" />
              Claimed · self-reported
            </button>
            <button onClick={() => setSelectedNode('demonstrated')} type="button">
              <span className="node-key node-key-demonstrated" aria-hidden="true" />
              Demonstrated · eligible evidence
            </button>
          </div>
          <p className="visual-disclaimer">Illustrative visual only · no user data</p>
          {selectedNode && (
            <div className="node-explainer" role="status">
              <button
                aria-label="Close skill state explanation"
                className="node-explainer-close"
                onClick={() => setSelectedNode(null)}
                type="button"
              >
                ×
              </button>
              <p className="eyebrow">{selectedNode === 'claimed' ? 'Claimed' : 'Demonstrated'}</p>
              <p>
                {selectedNode === 'claimed'
                  ? 'A self-reported skill claim. It does not create evidence.'
                  : 'A design signal for eligible evidence. It is not a user score.'}
              </p>
              <small>Illustrative state · not connected to a user profile</small>
            </div>
          )}
          {debug && !sceneEnabled && <output className="motion-debug">static fallback</output>}
          <nav className="stage-nav" aria-label="Practice Loop stages">
            {stages.map((stage, index) => (
              <a
                aria-current={activeStage === stage.id ? 'step' : undefined}
                href={`#${stage.id}`}
                key={stage.id}
              >
                <span>{String(index + 1).padStart(2, '0')}</span>
                {stage.label}
              </a>
            ))}
          </nav>
        </aside>

        <div className="landing-story">
          <section className="story-act story-hero" id="claim">
            <p className="eyebrow">Evidence-based placement practice</p>
            <h1>Practice that <span>proves itself.</span></h1>
            <p className="story-copy">
              A claim can start the loop. Demonstrated skill comes from traceable
              practice—not a guess, a résumé line, or an AI-generated score.
            </p>
            <a className="landing-cta" href="#prove">Follow the loop <span aria-hidden="true">↓</span></a>
          </section>

          {stages.slice(1).map((stage, index) => (
            <section
              className={`story-act story-act-${stage.id}`}
              id={stage.id}
              key={stage.id}
            >
              <p className="eyebrow">0{index + 2} / {stage.label}</p>
              <h2 className="story-copy">{stage.title}</h2>
              <p className="story-copy">{stage.text}</p>
              {stage.id === 'place' && (
                <a className="landing-cta" href="/login">Begin with your goals <span aria-hidden="true">↗</span></a>
              )}
            </section>
          ))}
          <footer className="landing-footer">
            <a className="landing-brand" href="/">Sadhana Labs</a>
            <p>Sadhana means disciplined, deliberate practice. This is an engineering and testing environment—not a placement guarantee.</p>
          </footer>
        </div>
      </div>
    </main>
  )
}
