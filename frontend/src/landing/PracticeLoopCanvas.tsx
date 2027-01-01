import { Suspense, useEffect, useRef, useState } from 'react'
import { createRoot, events, extend } from '@react-three/fiber'
import {
  AmbientLight,
  BufferAttribute,
  BufferGeometry,
  DirectionalLight,
  Group,
  InstancedMesh,
  Mesh,
  MeshBasicMaterial,
  MeshStandardMaterial,
  Object3D,
  Points,
  PointLight,
  PointsMaterial,
  SphereGeometry,
  TorusGeometry,
} from 'three'
import { PracticeLoopScene, type NodeKind, type SceneQuality } from './PracticeLoopScene'

extend({
  AmbientLight,
  BufferAttribute,
  BufferGeometry,
  DirectionalLight,
  Group,
  InstancedMesh,
  Mesh,
  MeshBasicMaterial,
  MeshStandardMaterial,
  Object3D,
  Points,
  PointLight,
  PointsMaterial,
  SphereGeometry,
  TorusGeometry,
})

interface PracticeLoopCanvasProps {
  onNodeSelect: (kind: NodeKind, index: number) => void
  onReady: () => void
  onFailure: () => void
  debug: boolean
}

export function PracticeLoopCanvas({
  onNodeSelect,
  onReady,
  onFailure,
  debug,
}: PracticeLoopCanvasProps) {
  const host = useRef<HTMLDivElement>(null)
  const canvas = useRef<HTMLCanvasElement>(null)
  const root = useRef<ReturnType<typeof createRoot> | null>(null)
  const inView = useRef(false)
  const [ready, setReady] = useState(false)
  const [quality, setQuality] = useState<SceneQuality>('high')
  const [metrics, setMetrics] = useState({
    fps: 0,
    calls: 0,
    triangles: 0,
    frameMs: 0,
    dpr: 0,
  })
  const callbacks = useRef({ onFailure, onNodeSelect, onReady })

  useEffect(() => {
    callbacks.current = { onFailure, onNodeSelect, onReady }
  }, [onFailure, onNodeSelect, onReady])

  useEffect(() => {
    const element = host.current
    const surface = canvas.current
    if (!element || !surface) return
    const bounds = element.getBoundingClientRect()
    const renderer = root.current ?? createRoot(surface)
    root.current = renderer
    let disposed = false
    renderer
      .configure({
        camera: { fov: 40, position: [0, 0, 6.3] },
        dpr: [1, 1.5],
        events,
        frameloop: 'never',
        gl: { alpha: true, antialias: false, powerPreference: 'low-power' },
        onCreated: ({ gl, events: pointerEvents }) => {
          gl.setClearColor('#191c19', 0)
          pointerEvents.connect?.(element)
        },
        size: {
          height: bounds.height,
          left: bounds.left,
          top: bounds.top,
          width: bounds.width,
        },
      })
      .then(() => {
        if (!disposed) setReady(true)
      })
      .catch((error: unknown) => {
        if (disposed) return
        console.error('Practice Loop renderer failed; using its static fallback.', error)
        callbacks.current.onFailure()
      })

    const reportConfigurationFailure = (error: unknown) => {
      if (disposed) return
      console.error('Practice Loop renderer configuration failed; using its static fallback.', error)
      callbacks.current.onFailure()
    }
    const observer = new IntersectionObserver(
      ([entry]) => {
        inView.current = entry.isIntersecting
        renderer
          .configure({ frameloop: inView.current && !document.hidden ? 'always' : 'never' })
          .catch(reportConfigurationFailure)
      },
      { threshold: 0.05 },
    )
    observer.observe(element)
    const visibility = () => {
      renderer
        .configure({ frameloop: inView.current && !document.hidden ? 'always' : 'never' })
        .catch(reportConfigurationFailure)
    }
    const resizeObserver = new ResizeObserver(([entry]) => {
      renderer
        .configure({
          size: {
            height: entry.contentRect.height,
            left: entry.target.getBoundingClientRect().left,
            top: entry.target.getBoundingClientRect().top,
            width: entry.contentRect.width,
          },
        })
        .catch(reportConfigurationFailure)
    })
    resizeObserver.observe(element)
    document.addEventListener('visibilitychange', visibility)
    return () => {
      disposed = true
      observer.disconnect()
      resizeObserver.disconnect()
      document.removeEventListener('visibilitychange', visibility)
      renderer.unmount()
    }
  }, [])

  useEffect(() => {
    if (!ready || !root.current) return
    root.current
      .configure({
        dpr: quality === 'high' ? [1, 1.5] : quality === 'medium' ? [1, 1.35] : 1,
      })
      .catch((error: unknown) => {
        console.error('Practice Loop quality configuration failed; using its static fallback.', error)
        callbacks.current.onFailure()
      })
    root.current.render(
      <Suspense fallback={null}>
        <PracticeLoopScene
          onMetrics={(fps, calls, triangles, frameMs, dpr) =>
            setMetrics({ fps, calls, triangles, frameMs, dpr })
          }
          onNodeSelect={(kind, index) => callbacks.current.onNodeSelect(kind, index)}
          onQualityChange={setQuality}
          quality={quality}
        />
      </Suspense>,
    )
    callbacks.current.onReady()
  }, [quality, ready])

  return (
    <div
      aria-label="Interactive Practice Loop: hollow claimed nodes and solid evidence nodes"
      className="practice-canvas"
      ref={host}
      role="img"
    >
      <canvas aria-hidden="true" ref={canvas} />
      {debug && (
        <output className="motion-debug" aria-live="off">
          {Math.round(metrics.fps)} fps · frame {metrics.frameMs} ms · {metrics.dpr.toFixed(2)} dpr · {metrics.calls} calls · {metrics.triangles.toLocaleString()} tris · {quality}
        </output>
      )}
    </div>
  )
}
