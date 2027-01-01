import { useEffect, useMemo, useRef } from 'react'
import {
  BufferAttribute,
  BufferGeometry,
  Color,
  DoubleSide,
  InstancedMesh,
  Matrix4,
  Object3D,
  SphereGeometry,
  TorusGeometry,
} from 'three'
import { PerformanceMonitor } from '@react-three/drei/core/PerformanceMonitor.js'
import { useFrame } from '@react-three/fiber'

export type NodeKind = 'claimed' | 'demonstrated'
export type SceneQuality = 'high' | 'medium' | 'low'

interface SceneProps {
  quality: SceneQuality
  onQualityChange: (quality: SceneQuality) => void
  onNodeSelect: (kind: NodeKind, index: number) => void
  onMetrics: (
    fps: number,
    drawCalls: number,
    triangles: number,
    frameMs: number,
    dpr: number,
  ) => void
}

function createMobiusGeometry(segments: number, across: number): BufferGeometry {
  const positions: number[] = []
  const indices: number[] = []
  for (let i = 0; i < segments; i += 1) {
    const u = (i / segments) * Math.PI * 2
    for (let j = 0; j <= across; j += 1) {
      const v = ((j / across) * 2 - 1) * 0.24
      const radius = 2.05 + v * Math.cos(u / 2)
      positions.push(
        radius * Math.cos(u),
        radius * Math.sin(u),
        v * Math.sin(u / 2),
      )
    }
  }
  for (let i = 0; i < segments; i += 1) {
    const nextI = (i + 1) % segments
    for (let j = 0; j < across; j += 1) {
      const current = i * (across + 1) + j
      const next = current + 1
      const seamJ = i === segments - 1 ? across - j : j
      const nextCurrent = nextI * (across + 1) + seamJ
      const nextNext = nextI * (across + 1) + (
        i === segments - 1 ? seamJ - 1 : j + 1
      )
      indices.push(current, next, nextCurrent, next, nextNext, nextCurrent)
    }
  }
  const geometry = new BufferGeometry()
  geometry.setAttribute('position', new BufferAttribute(new Float32Array(positions), 3))
  geometry.setIndex(indices)
  geometry.computeVertexNormals()
  return geometry
}

function OrbitalNodes({
  count,
  kind,
  meshRef,
  onSelect,
}: {
  count: number
  kind: NodeKind
  meshRef: React.RefObject<InstancedMesh | null>
  onSelect: (kind: NodeKind, index: number) => void
}) {
  const dummy = useMemo(() => new Object3D(), [])
  const geometry = useMemo(
    () => kind === 'claimed'
      ? new TorusGeometry(0.09, 0.025, 6, 12)
      : new SphereGeometry(0.095, 8, 8),
    [kind],
  )

  useEffect(() => {
    if (!meshRef.current) return
    const matrix = new Matrix4()
    for (let i = 0; i < count; i += 1) {
      const angle = (i / count) * Math.PI * 2
      const phase = kind === 'claimed' ? 0.15 : 0.55
      dummy.position.set(
        2.08 * Math.cos(angle + phase),
        2.08 * Math.sin(angle + phase),
        0.34 * Math.sin(angle * 2),
      )
      dummy.rotation.set(0, -angle, kind === 'claimed' ? Math.PI / 2 : 0)
      dummy.scale.setScalar(1)
      dummy.updateMatrix()
      matrix.copy(dummy.matrix)
      meshRef.current.setMatrixAt(i, matrix)
    }
    meshRef.current.instanceMatrix.needsUpdate = true
  }, [count, dummy, kind, meshRef])

  return (
    <instancedMesh
      args={[geometry, undefined, count]}
      onClick={(event) => {
        event.stopPropagation()
        if (event.instanceId !== undefined) onSelect(kind, event.instanceId)
      }}
      onPointerOut={() => { document.body.style.cursor = 'auto' }}
      onPointerOver={() => { document.body.style.cursor = 'pointer' }}
      ref={meshRef}
    >
      <meshStandardMaterial
        color={kind === 'claimed' ? '#f3efdf' : '#b7f36b'}
        emissive={kind === 'demonstrated' ? new Color('#7aa33e') : new Color('#000000')}
        emissiveIntensity={0.45}
        roughness={0.34}
        side={DoubleSide}
        transparent={kind === 'claimed'}
        opacity={kind === 'claimed' ? 0.85 : 1}
      />
    </instancedMesh>
  )
}

export function PracticeLoopScene({
  quality,
  onQualityChange,
  onNodeSelect,
  onMetrics,
}: SceneProps) {
  const orbit = useRef<Object3D>(null)
  const claimed = useRef<InstancedMesh>(null)
  const demonstrated = useRef<InstancedMesh>(null)
  const mobius = useMemo(
    () => createMobiusGeometry(
      quality === 'high' ? 192 : quality === 'medium' ? 152 : 112,
      quality === 'high' ? 24 : quality === 'medium' ? 18 : 14,
    ),
    [quality],
  )
  const particles = useMemo(() => {
    const coords = new Float32Array(
      quality === 'high' ? 720 : quality === 'medium' ? 450 : 270,
    )
    for (let i = 0; i < coords.length; i += 3) {
      const angle = i * 0.017
      const radius = 2.55 + ((i * 13) % 70) / 100
      coords[i] = Math.cos(angle) * radius
      coords[i + 1] = (((i * 17) % 100) / 100 - 0.5) * 2.4
      coords[i + 2] = Math.sin(angle) * radius
    }
    return coords
  }, [quality])
  const lastMetrics = useRef({ elapsed: 0, frames: 0 })
  const lastFrameMs = useRef(0)

  useFrame((state, delta) => {
    const frameDelta = Math.min(delta, 0.05)
    if (orbit.current) {
      orbit.current.rotation.y += frameDelta * 0.12
      orbit.current.rotation.x = Math.sin(state.clock.elapsedTime * 0.15) * 0.08
    }
    lastMetrics.current.elapsed += delta
    lastMetrics.current.frames += 1
    lastFrameMs.current = Math.ceil(delta * 1000)
    if (lastMetrics.current.elapsed >= 1) {
      onMetrics(
        lastMetrics.current.frames / lastMetrics.current.elapsed,
        state.gl.info.render.calls,
        state.gl.info.render.triangles,
        lastFrameMs.current,
        state.gl.getPixelRatio(),
      )
      lastMetrics.current = { elapsed: 0, frames: 0 }
    }
  })

  return (
    <>
      <PerformanceMonitor
        onDecline={() => onQualityChange(quality === 'high' ? 'medium' : 'low')}
        onIncline={() => onQualityChange(quality === 'low' ? 'medium' : 'high')}
      />
      <ambientLight intensity={1.2} />
      <directionalLight color="#f3efdf" intensity={2} position={[3, 4, 5]} />
      <pointLight color="#b7f36b" intensity={12} position={[-3, 1, -3]} />
      <group ref={orbit}>
        <mesh geometry={mobius}>
          <meshStandardMaterial
            color="#4d5548"
            metalness={0.12}
            roughness={0.52}
            side={DoubleSide}
          />
        </mesh>
        <mesh>
          <torusGeometry args={[2.06, 0.012, 5, 192]} />
          <meshBasicMaterial color="#b7f36b" />
        </mesh>
        <OrbitalNodes
          count={quality === 'low' ? 10 : 15}
          kind="claimed"
          meshRef={claimed}
          onSelect={onNodeSelect}
        />
        <OrbitalNodes
          count={quality === 'low' ? 10 : 15}
          kind="demonstrated"
          meshRef={demonstrated}
          onSelect={onNodeSelect}
        />
        <points>
          <bufferGeometry>
            <bufferAttribute attach="attributes-position" args={[particles, 3]} />
          </bufferGeometry>
          <pointsMaterial
            color="#f3efdf"
            depthWrite={false}
            opacity={0.52}
            size={0.025}
            sizeAttenuation
            transparent
          />
        </points>
      </group>
    </>
  )
}
