import { useEffect, useLayoutEffect, useMemo, useRef } from 'react'
import type { RefObject } from 'react'
import { Canvas, useFrame, useThree } from '@react-three/fiber'
import { OrbitControls } from '@react-three/drei'
import * as THREE from 'three'
import type { DriverView, OrderView, Point } from './types'
import { easedHeading, followCameraTargets } from './followCamera'
import { makeBuildings, makeRoadDashes } from './cityLayout'
import type { BuildingSpec } from './cityLayout'

type Props = {
  drivers: DriverView[]
  orders: OrderView[]
  nowMinutes: () => number
  selectedDriver: number | null
  onSelectDriver: (id: number) => void
  viewMode: 'overview' | 'follow'
}

type DriverPose = { point: Point; heading: number }
type DriverPoses = RefObject<Map<number, DriverPose>>

function coordinate(point: Point, height = 0): [number, number, number] {
  return [point[0], height, point[1]]
}

function positionOnRoute(waypoints: Point[], progress: number): { point: Point; direction: Point } {
  if (waypoints.length === 0) return { point: [0, 0], direction: [0, 1] }
  if (waypoints.length === 1) return { point: waypoints[0], direction: [0, 1] }
  const lengths = waypoints.slice(1).map((point, index) =>
    Math.hypot(point[0] - waypoints[index][0], point[1] - waypoints[index][1]))
  const total = lengths.reduce((sum, length) => sum + length, 0)
  if (total === 0) return { point: waypoints[0], direction: [0, 1] }
  let traveled = THREE.MathUtils.clamp(progress, 0, 1) * total
  for (let index = 0; index < lengths.length; index++) {
    const start = waypoints[index]
    const end = waypoints[index + 1]
    const length = lengths[index]
    if (traveled <= length || index === lengths.length - 1) {
      const fraction = length === 0 ? 1 : traveled / length
      return {
        point: [THREE.MathUtils.lerp(start[0], end[0], fraction),
          THREE.MathUtils.lerp(start[1], end[1], fraction)],
        direction: [end[0] - start[0], end[1] - start[1]],
      }
    }
    traveled -= length
  }
  return { point: waypoints[waypoints.length - 1], direction: [0, 1] }
}

function Building({ block }: { block: BuildingSpec }) {
  const rows = Array.from({ length: block.windowRows }, (_, index) => index)
  const windowY = (row: number) => 0.24 + row * (block.height - 0.43)
    / Math.max(1, block.windowRows - 1)
  return <group position={[block.x, 0, block.z]}>
    <mesh position={[0, 0.007, 0]} receiveShadow>
      <boxGeometry args={[0.54, 0.025, 0.54]} />
      <meshStandardMaterial color="#373942" roughness={1} />
    </mesh>
    <mesh position={[0, block.height / 2 + 0.02, 0]} castShadow receiveShadow>
      <boxGeometry args={[block.width, block.height, block.depth]} />
      <meshStandardMaterial color={block.shade} roughness={0.86} />
    </mesh>
    <mesh position={[0, block.height + 0.035, 0]} castShadow>
      <boxGeometry args={[block.width + 0.025, 0.035, block.depth + 0.025]} />
      <meshStandardMaterial color="#343747" roughness={0.9} />
    </mesh>
    {block.roof === 'unit' ? <mesh position={[0.06, block.height + 0.09, 0]} castShadow>
      <boxGeometry args={[0.13, 0.09, 0.12]} />
      <meshStandardMaterial color="#666b73" roughness={0.8} />
    </mesh> : null}
    {block.roof === 'tower' ? <mesh position={[0.04, block.height + 0.12, 0.02]} castShadow>
      <cylinderGeometry args={[0.012, 0.012, 0.17, 6]} />
      <meshStandardMaterial color="#9a9ba5" metalness={0.2} />
    </mesh> : null}
    <mesh position={[0, 0.10, -block.depth / 2 - 0.006]}>
      <boxGeometry args={[0.085, 0.16, 0.012]} />
      <meshStandardMaterial color="#242638" roughness={0.65} />
    </mesh>
    {rows.flatMap((row) => [-1, 1].map((side, column) => {
      const lit = block.litWindows[row * 4 + column]
      const color = lit ? '#e5c989' : '#51647c'
      return <mesh key={`front-${row}-${column}`}
        position={[side * block.width * 0.23, windowY(row),
          -block.depth / 2 - 0.008]}>
        <boxGeometry args={[0.06, 0.075, 0.008]} />
        <meshStandardMaterial color={color} emissive={color}
          emissiveIntensity={lit ? 0.45 : 0.08} roughness={0.25} />
      </mesh>
    }))}
    {rows.flatMap((row) => [-1, 1].map((side, column) => {
      const lit = block.litWindows[row * 4 + 2 + column]
      const color = lit ? '#e5c989' : '#51647c'
      return <mesh key={`side-${row}-${column}`}
        position={[block.width / 2 + 0.008, windowY(row),
          side * block.depth * 0.23]}>
        <boxGeometry args={[0.008, 0.075, 0.06]} />
        <meshStandardMaterial color={color} emissive={color}
          emissiveIntensity={lit ? 0.45 : 0.08} roughness={0.25} />
      </mesh>
    }))}
  </group>
}

function Buildings() {
  const blocks = useMemo(() => makeBuildings(), [])
  return <group>{blocks.map((block) => <Building key={`${block.x}-${block.z}`}
    block={block} />)}</group>
}

function RoadMarkings() {
  const dashes = useMemo(() => makeRoadDashes(), [])
  const ref = useRef<THREE.InstancedMesh>(null)
  useLayoutEffect(() => {
    if (!ref.current) return
    const transform = new THREE.Object3D()
    dashes.forEach((dash, index) => {
      transform.position.set(dash.x, 0.006, dash.z)
      transform.rotation.set(0, dash.horizontal ? Math.PI / 2 : 0, 0)
      transform.updateMatrix()
      ref.current?.setMatrixAt(index, transform.matrix)
    })
    ref.current.instanceMatrix.needsUpdate = true
  }, [dashes])
  return <instancedMesh ref={ref} args={[undefined, undefined, dashes.length]}
    frustumCulled={false}>
    <boxGeometry args={[0.026, 0.006, 0.11]} />
    <meshBasicMaterial color="#c9a63e" />
  </instancedMesh>
}

function Roads() {
  return <group>
    <mesh rotation={[-Math.PI / 2, 0, 0]} position={[5, -0.055, 5]} receiveShadow>
      <planeGeometry args={[11, 11]} />
      <meshStandardMaterial color="#242832" roughness={1} />
    </mesh>
    {Array.from({ length: 11 }, (_, index) => <group key={index}>
      <mesh position={[index, -0.018, 5]} receiveShadow>
        <boxGeometry args={[0.44, 0.035, 10.2]} />
        <meshStandardMaterial color="#111317" roughness={1} />
      </mesh>
      <mesh position={[5, -0.017, index]} receiveShadow>
        <boxGeometry args={[10.2, 0.035, 0.44]} />
        <meshStandardMaterial color="#111317" roughness={1} />
      </mesh>
    </group>)}
    <RoadMarkings />
  </group>
}

function DriverMarker({ driver, nowMinutes, selected, onSelect, poses }: {
  driver: DriverView
  nowMinutes: () => number
  selected: boolean
  onSelect: () => void
  poses: DriverPoses
}) {
  const ref = useRef<THREE.Group>(null)
  useFrame((_, delta) => {
    if (!ref.current) return
    let point = driver.position
    if (driver.leg) {
      const duration = driver.leg.arrivalTime - driver.leg.startTime
      const progress = duration <= 0 ? 1 : THREE.MathUtils.clamp(
        (nowMinutes() - driver.leg.startTime) / duration, 0, 1,
      )
      const location = positionOnRoute(driver.leg.waypoints, progress)
      point = location.point
      if (location.direction[0] !== 0 || location.direction[1] !== 0) {
        const target = Math.atan2(location.direction[0], location.direction[1])
        ref.current.rotation.y = easedHeading(ref.current.rotation.y, target, delta)
      }
    }
    ref.current.position.set(point[0], 0.19, point[1])
    poses.current.set(driver.id, { point, heading: ref.current.rotation.y })
  })
  const color = driver.status === 'available' ? '#55d7ae'
    : driver.status === 'to_pickup' ? '#ffb65c' : '#7296ff'
  return <group ref={ref} position={coordinate(driver.position, 0.19)}
    onClick={(event) => { event.stopPropagation(); onSelect() }}>
    <mesh position={[0, 0.76, 0]}>
      <cylinderGeometry args={[0.012, 0.012, 1.3, 6]} />
      <meshBasicMaterial color={color} transparent opacity={0.46} />
    </mesh>
    <mesh position={[0, 1.45, 0]}>
      <sphereGeometry args={[selected ? 0.17 : 0.12, 12, 12]} />
      <meshStandardMaterial color={color} emissive={color} emissiveIntensity={0.85} />
    </mesh>
    {selected ? <mesh rotation={[-Math.PI / 2, 0, 0]} position={[0, -0.15, 0]}>
      <ringGeometry args={[0.19, 0.24, 24]} />
      <meshBasicMaterial color="#ffffff" side={THREE.DoubleSide} />
    </mesh> : null}
    <mesh castShadow>
      <boxGeometry args={[0.21, 0.13, 0.31]} />
      <meshStandardMaterial color={color} emissive={color} emissiveIntensity={0.22} />
    </mesh>
    <mesh position={[0, 0.085, -0.02]} castShadow>
      <boxGeometry args={[0.15, 0.055, 0.15]} />
      <meshStandardMaterial color="#d9e3f0" />
    </mesh>
  </group>
}

function CameraRig({ mode, selectedDriver, poses }: {
  mode: 'overview' | 'follow'
  selectedDriver: number | null
  poses: DriverPoses
}) {
  const { camera } = useThree()
  const followedId = useRef<number | null>(null)
  const lookTarget = useRef(new THREE.Vector3(5, 0, 5))

  useEffect(() => {
    if (camera instanceof THREE.PerspectiveCamera) {
      camera.fov = mode === 'follow' ? 65 : 38
      camera.updateProjectionMatrix()
    }
    if (mode === 'overview') {
      camera.position.set(12, 16, 12)
      camera.lookAt(5, 0, 5)
      followedId.current = null
    }
  }, [camera, mode])

  useFrame((_, delta) => {
    if (mode !== 'follow' || selectedDriver === null) return
    const pose = poses.current.get(selectedDriver)
    if (!pose) return
    const target = followCameraTargets(pose.point, pose.heading)
    const desiredPosition = new THREE.Vector3(...target.position)
    const desiredLookTarget = new THREE.Vector3(...target.lookAt)
    if (followedId.current !== selectedDriver) {
      camera.position.copy(desiredPosition)
      lookTarget.current.copy(desiredLookTarget)
      followedId.current = selectedDriver
    } else {
      const blend = 1 - Math.exp(-10 * delta)
      camera.position.lerp(desiredPosition, blend)
      lookTarget.current.lerp(desiredLookTarget, blend)
    }
    camera.lookAt(lookTarget.current)
  })
  return null
}

function OrderMarker({ order }: { order: OrderView }) {
  if (order.status === 'delivered' || order.status === 'picked_up') return null
  const color = order.status === 'pending' ? '#f86cd6' : '#ef4d9e'
  return <group position={coordinate(order.pickup, 0.12)}>
    <mesh rotation={[-Math.PI / 2, 0, 0]}>
      <ringGeometry args={[0.11, 0.16, 20]} />
      <meshBasicMaterial color={color} side={THREE.DoubleSide} />
    </mesh>
    <mesh position={[0, 0.87, 0]}>
      <cylinderGeometry args={[0.012, 0.012, 1.6, 6]} />
      <meshBasicMaterial color={color} transparent opacity={0.55} />
    </mesh>
    <mesh position={[0, 1.7, 0]}>
      <octahedronGeometry args={[0.19]} />
      <meshStandardMaterial color={color} emissive={color} emissiveIntensity={0.8} />
    </mesh>
  </group>
}

function DropoffMarker({ order }: { order: OrderView }) {
  if (order.status !== 'picked_up') return null
  const color = '#f6e66c'
  return <group position={coordinate(order.dropoff, 0.12)}>
    <mesh rotation={[-Math.PI / 2, 0, 0]}>
      <ringGeometry args={[0.13, 0.19, 20]} />
      <meshBasicMaterial color={color} side={THREE.DoubleSide} />
    </mesh>
    <mesh position={[0, 0.85, 0]}>
      <cylinderGeometry args={[0.012, 0.012, 1.6, 6]} />
      <meshBasicMaterial color={color} transparent opacity={0.65} />
    </mesh>
    <mesh position={[0, 1.7, 0]}>
      <boxGeometry args={[0.24, 0.24, 0.24]} />
      <meshStandardMaterial color={color} emissive={color} emissiveIntensity={0.9} />
    </mesh>
  </group>
}

function ActiveRoute({ driver }: { driver: DriverView | undefined }) {
  if (!driver?.leg) return null
  const { waypoints, phase } = driver.leg
  const color = phase === 'to_pickup' ? '#ffb65c' : '#7296ff'
  return <group>{waypoints.slice(1).map((to, index) => {
    const from = waypoints[index]
    const length = Math.hypot(to[0] - from[0], to[1] - from[1])
    if (length === 0) return null
    const midpoint: [number, number, number] = [(from[0] + to[0]) / 2, 0.1, (from[1] + to[1]) / 2]
    const angle = Math.atan2(to[0] - from[0], to[1] - from[1])
    return <mesh key={index} position={midpoint} rotation={[0, angle, 0]}>
      <boxGeometry args={[0.045, 0.012, length]} />
      <meshBasicMaterial color={color} transparent opacity={0.8} />
    </mesh>
  })}</group>
}

export default function CityScene({ drivers, orders, nowMinutes, selectedDriver, onSelectDriver,
  viewMode }: Props) {
  const selected = drivers.find((driver) => driver.id === selectedDriver)
  const poses = useRef(new Map<number, DriverPose>())
  return <Canvas shadows camera={{ position: [12, 16, 12], fov: 38, near: 0.1, far: 100 }}>
    <color attach="background" args={['#131527']} />
    <fog attach="fog" args={['#131527', 16, 36]} />
    <ambientLight intensity={1.6} />
    <directionalLight position={[7, 14, 5]} intensity={2.2} castShadow shadow-mapSize={[2048, 2048]} />
    <Roads />
    <Buildings />
    {orders.map((order) => <group key={order.id}>
      <OrderMarker order={order} /><DropoffMarker order={order} />
    </group>)}
    {drivers.map((driver) => <DriverMarker key={driver.id} driver={driver}
      nowMinutes={nowMinutes} selected={driver.id === selectedDriver}
      onSelect={() => onSelectDriver(driver.id)} poses={poses} />)}
    <ActiveRoute driver={selected} />
    <CameraRig mode={viewMode} selectedDriver={selectedDriver} poses={poses} />
    {viewMode === 'overview' ? <OrbitControls target={[5, 0, 5]} minDistance={7}
      maxDistance={32} maxPolarAngle={Math.PI / 2.15} enableDamping /> : null}
  </Canvas>
}
