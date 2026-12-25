import { useCallback, useEffect, useMemo, useRef, useState } from 'react'
import CityScene from './CityScene'
import { nextAutoDriver } from './driverSelection'
import { milestoneForEvent } from './followMilestones'
import type { FollowMilestone } from './followMilestones'
import type { DriverView, FinalMetrics, OrderView, Point, StreamMessage } from './types'

type Policy = 'oldest_order_greedy' | 'cheapest_pair_greedy' | 'optimal_matching'
type Scenario = 'low' | 'medium' | 'high'
type Connection = 'idle' | 'preparing' | 'live' | 'finished' | 'error'

const policyLabels: Record<Policy, string> = {
  oldest_order_greedy: 'Oldest order greedy',
  cheapest_pair_greedy: 'Cheapest pair greedy',
  optimal_matching: 'Optimal matching',
}

const apiBase = import.meta.env.VITE_API_BASE ?? window.location.origin

function timeLabel(minutes: number): string {
  const total = Math.floor(Math.max(0, minutes) * 60)
  const hours = Math.floor(total / 3600)
  const mins = Math.floor((total % 3600) / 60)
  const seconds = total % 60
  return `${String(hours).padStart(2, '0')}:${String(mins).padStart(2, '0')}:${String(seconds).padStart(2, '0')}`
}

function decimal(value: number | null | undefined, unit = ''): string {
  return value == null ? '—' : `${value.toFixed(1)}${unit}`
}

function eventDescription(message: StreamMessage): string | null {
  const data = message.data
  switch (message.type) {
    case 'order_arrived': return `Order #${data.order_id} entered the queue`
    case 'driver_assigned': return `Driver #${data.driver_id} assigned to order #${data.order_id}`
    case 'order_picked_up': return `Order #${data.order_id} picked up`
    case 'order_delivered': return `Order #${data.order_id} delivered`
    default: return null
  }
}

export default function App() {
  const [scenario, setScenario] = useState<Scenario>('medium')
  const [policy, setPolicy] = useState<Policy>('optimal_matching')
  const [seed, setSeed] = useState(42)
  const [fleetSize, setFleetSize] = useState(5)
  const [speed, setSpeed] = useState(240)
  const [connection, setConnection] = useState<Connection>('idle')
  const [error, setError] = useState('')
  const [drivers, setDrivers] = useState<DriverView[]>([])
  const [orders, setOrders] = useState<OrderView[]>([])
  const [selectedDriver, setSelectedDriver] = useState<number | null>(null)
  const [autoDriverId, setAutoDriverId] = useState<number | null>(null)
  const [viewMode, setViewMode] = useState<'overview' | 'follow'>('overview')
  const [metrics, setMetrics] = useState<FinalMetrics | null>(null)
  const [feed, setFeed] = useState<{ time: number; text: string }[]>([])
  const [milestones, setMilestones] = useState<(FollowMilestone & { id: number })[]>([])
  const [displayMinute, setDisplayMinute] = useState(0)
  const socketRef = useRef<WebSocket | null>(null)
  const clockRef = useRef({ base: 0, receivedAt: performance.now(), speed: 240, running: false })
  const milestoneTimers = useRef(new Set<number>())
  const milestoneSequence = useRef(0)
  const activeDriverId = selectedDriver ?? autoDriverId
  const followContext = useRef({ viewMode, activeDriverId })

  const nowMinutes = useCallback(() => {
    const clock = clockRef.current
    if (!clock.running) return clock.base
    return Math.min(480, clock.base + (performance.now() - clock.receivedAt) * clock.speed / 60_000)
  }, [])

  useEffect(() => {
    const timer = window.setInterval(() => setDisplayMinute(nowMinutes()), 100)
    return () => window.clearInterval(timer)
  }, [nowMinutes])

  useEffect(() => () => {
    socketRef.current?.close()
    milestoneTimers.current.forEach((timer) => window.clearTimeout(timer))
  }, [])

  useEffect(() => {
    followContext.current = { viewMode, activeDriverId }
    if (viewMode === 'overview') setMilestones([])
  }, [viewMode, activeDriverId])

  useEffect(() => {
    setAutoDriverId((current) => nextAutoDriver(drivers, current))
  }, [drivers])

  const counts = useMemo(() => ({
    pending: orders.filter((order) => order.status === 'pending').length,
    active: orders.filter((order) => order.status === 'assigned' || order.status === 'picked_up').length,
    delivered: orders.filter((order) => order.status === 'delivered').length,
    available: drivers.filter((driver) => driver.status === 'available').length,
  }), [orders, drivers])

  function showMilestone(milestone: FollowMilestone) {
    const id = milestoneSequence.current++
    setMilestones((current) => [...current.slice(-2), { ...milestone, id }])
    const timer = window.setTimeout(() => {
      setMilestones((current) => current.filter((item) => item.id !== id))
      milestoneTimers.current.delete(timer)
    }, 2800)
    milestoneTimers.current.add(timer)
  }

  function reset(preserveView = false) {
    socketRef.current?.close()
    socketRef.current = null
    milestoneTimers.current.forEach((timer) => window.clearTimeout(timer))
    milestoneTimers.current.clear()
    setMilestones([])
    followContext.current = { viewMode, activeDriverId: null }
    clockRef.current = { base: 0, receivedAt: performance.now(), speed, running: false }
    setDrivers([])
    setOrders([])
    setSelectedDriver(null)
    setAutoDriverId(null)
    if (!preserveView) setViewMode('overview')
    setFeed([])
    setMetrics(null)
    setDisplayMinute(0)
    setError('')
    setConnection('idle')
  }

  async function startRun() {
    reset(true)
    setConnection('preparing')
    try {
      const response = await fetch(new URL('/api/runs', apiBase), {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ scenario, policy, seed, fleet_size: fleetSize,
          duration_minutes: 480, playback_speed: speed }),
      })
      if (!response.ok) throw new Error(`Unable to create run (${response.status})`)
      const run = await response.json() as { run_id: string }
      const url = new URL(`/api/runs/${run.run_id}/stream`, apiBase)
      url.protocol = url.protocol === 'https:' ? 'wss:' : 'ws:'
      const socket = new WebSocket(url)
      socketRef.current = socket
      socket.onmessage = (event) => {
        if (socketRef.current !== socket) return
        const message = JSON.parse(event.data) as StreamMessage
        const milestone = milestoneForEvent(message, followContext.current.activeDriverId,
          followContext.current.viewMode)
        if (milestone) showMilestone(milestone)
        clockRef.current = {
          base: message.sim_time_minutes, receivedAt: performance.now(),
          speed, running: message.type !== 'run_finished',
        }
        const data = message.data
        if (message.type === 'run_started') {
          const initialDrivers = data.drivers as { id: number; position: Point }[]
          setDrivers(initialDrivers.map((item) => ({
            id: item.id, position: item.position, status: 'available',
          })))
          setConnection('live')
        } else if (message.type === 'order_arrived') {
          setOrders((current) => [...current, {
            id: data.order_id as number, pickup: data.pickup as Point,
            dropoff: data.dropoff as Point, status: 'pending',
          }])
        } else if (message.type === 'driver_assigned') {
          setOrders((current) => current.map((item) => item.id === data.order_id
            ? { ...item, status: 'assigned' } : item))
          setDrivers((current) => current.map((item) => item.id === data.driver_id
            ? { ...item, status: 'to_pickup', orderId: data.order_id as number } : item))
        } else if (message.type === 'leg_started') {
          setDrivers((current) => current.map((item) => item.id === data.driver_id ? {
            ...item,
            leg: {
              from: data.from as Point, to: data.to as Point,
              waypoints: data.waypoints as Point[],
              startTime: message.sim_time_minutes,
              arrivalTime: data.arrival_time_minutes as number,
              phase: data.phase as 'to_pickup' | 'to_dropoff',
            },
            status: data.phase === 'to_pickup' ? 'to_pickup' : 'to_dropoff',
          } : item))
        } else if (message.type === 'order_picked_up') {
          setOrders((current) => current.map((item) => item.id === data.order_id
            ? { ...item, status: 'picked_up' } : item))
        } else if (message.type === 'order_delivered') {
          setOrders((current) => current.map((item) => item.id === data.order_id
            ? { ...item, status: 'delivered' } : item))
          setDrivers((current) => current.map((item) => item.id === data.driver_id
            ? { ...item, position: data.position as Point, status: 'available',
                orderId: undefined, leg: undefined } : item))
        } else if (message.type === 'run_finished') {
          setMetrics(data.metrics as FinalMetrics)
          setConnection('finished')
        }
        const description = eventDescription(message)
        if (description) setFeed((current) => [
          { time: message.sim_time_minutes, text: description }, ...current,
        ].slice(0, 7))
      }
      socket.onerror = () => {
        if (socketRef.current === socket) {
          setError('The live stream disconnected. Check that the API is running.')
          setConnection('error')
        }
      }
      socket.onclose = () => {
        if (socketRef.current === socket) socketRef.current = null
      }
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : 'Could not start the simulation')
      setConnection('error')
    }
  }

  const selected = drivers.find((driver) => driver.id === activeDriverId)
  const progress = Math.min(100, displayMinute / 480 * 100)

  return <div className="app-shell">
    <header className="topbar">
      <div className="brand"><span className="brand-mark">D</span><div>
        <strong>DispatchLab</strong><small>LIVE CITY SIMULATION</small>
      </div></div>
      <div className="topbar-right"><span className={`status-dot ${connection}`} />
        <span>{connection === 'live' ? 'SIMULATION LIVE' : connection.toUpperCase()}</span>
        <span className="topbar-divider" /><span className="clock">{timeLabel(displayMinute)}</span>
      </div>
    </header>

    <main className="dashboard">
      <section className="scene-panel">
        <div className="scene-heading"><div><div className="eyebrow">SYNTHETIC CITY · 10 × 10 MI</div>
          <h1>Dispatch in motion<span>.</span></h1>
          <p>Watch each assignment reshape the city in real time.</p></div>
          <div className="view-controls">
            <label htmlFor="scene-driver-select">Driver to follow</label>
            <select id="scene-driver-select" value={selectedDriver ?? 'auto'}
              onChange={(event) => setSelectedDriver(event.target.value === 'auto'
                ? null : Number(event.target.value))}>
              <option value="auto">Auto · moving driver</option>
              {drivers.map((driver) => <option key={driver.id} value={driver.id}>
                Driver #{driver.id} · {driver.status.replaceAll('_', ' ')}
              </option>)}
            </select>
            <div className="view-switch" role="group" aria-label="Camera view">
              <button type="button" className={viewMode === 'overview' ? 'active' : ''}
                aria-pressed={viewMode === 'overview'} onClick={() => setViewMode('overview')}>
                ◈ City overview
              </button>
              <button type="button" className={viewMode === 'follow' ? 'active' : ''}
                aria-pressed={viewMode === 'follow'}
                onClick={() => setViewMode('follow')}>
                ◉ Follow driver
              </button>
            </div>
          </div>
        </div>
        <div className="scene-frame">
          <CityScene drivers={drivers} orders={orders} nowMinutes={nowMinutes}
            selectedDriver={activeDriverId} onSelectDriver={setSelectedDriver}
            viewMode={viewMode} />
          <div className="scene-overlay scene-overlay-top"><span className="live-indicator" />
            {connection === 'live' ? 'PLAYING' : connection === 'finished'
              ? 'RUN COMPLETE' : 'READY TO SIMULATE'}</div>
          {viewMode === 'follow' && milestones.length > 0 ? <div className="milestone-stack"
            role="status" aria-live="polite">
            {milestones.map((item) => <div className="milestone-toast" key={item.id}>
              <span className="milestone-plus">+1</span>
              <span><strong>{item.kind === 'pickup' ? 'ORDER PICKED UP' : 'ORDER DELIVERED'}</strong>
                <small>Driver #{item.driverId} · Order #{item.orderId}</small></span>
            </div>)}
          </div> : null}
          <div className="scene-overlay scene-overlay-bottom">
            <span><i className="legend-dot available" /> Available</span>
            <span><i className="legend-dot pickup" /> To pickup</span>
            <span><i className="legend-dot delivery" /> Delivering</span>
            <span><i className="legend-dot order" /> Order pickup</span>
            <span><i className="legend-dot dropoff" /> Drop-off</span>
          </div>
          {drivers.length === 0 ? <div className="scene-empty">
            <span className="scene-empty-icon">↗</span>
            <strong>Your city is ready.</strong>
            <span>Choose a scenario and launch the simulation.</span>
          </div> : null}
        </div>
        <div className="timeline-bar"><span>00:00</span><div className="progress-track">
          <div className="progress-fill" style={{ width: `${progress}%` }} />
        </div><span>08:00</span></div>
      </section>

      <aside className="sidebar">
        <section className="side-card setup-card"><div className="card-title-row">
          <div><div className="eyebrow">01 / CONTROL CENTER</div><h2>Configure run</h2></div>
          <span className="card-icon">⚙</span>
        </div>
          <label>Demand scenario<select value={scenario} onChange={(event) => setScenario(event.target.value as Scenario)}
            disabled={connection === 'live' || connection === 'preparing'}>
            <option value="low">Low · 2 orders/hr</option>
            <option value="medium">Medium · 3 orders/hr</option>
            <option value="high">High · 6 orders/hr</option>
          </select></label>
          <label>Dispatch algorithm<select value={policy} onChange={(event) => setPolicy(event.target.value as Policy)}
            disabled={connection === 'live' || connection === 'preparing'}>
            {Object.entries(policyLabels).map(([value, label]) =>
              <option key={value} value={value}>{label}</option>)}</select></label>
          <div className="field-row"><label>Seed<input type="number" value={seed}
            onChange={(event) => setSeed(Number(event.target.value))}
            disabled={connection === 'live' || connection === 'preparing'} /></label>
            <label>Fleet size<input type="number" min="1" max="100" value={fleetSize}
              onChange={(event) => setFleetSize(Number(event.target.value))}
              disabled={connection === 'live' || connection === 'preparing'} /></label></div>
          <label>Playback speed<select value={speed} onChange={(event) => setSpeed(Number(event.target.value))}
            disabled={connection === 'live' || connection === 'preparing'}>
            <option value={120}>120× · 4 minutes</option>
            <option value={240}>240× · 2 minutes</option>
            <option value={480}>480× · 1 minute</option>
          </select></label>
          <button className="primary-button" onClick={startRun}
            disabled={connection === 'live' || connection === 'preparing'}>
            {connection === 'preparing' ? 'Preparing run…' : '▶  Start simulation'}
          </button>
          {(connection === 'finished' || connection === 'error') ?
            <button className="text-button" onClick={() => reset()}>Reset view</button> : null}
          {error ? <p className="error-message">{error}</p> : null}
        </section>

        <section className="side-card stats-card"><div className="card-title-row">
          <div><div className="eyebrow">02 / LIVE TELEMETRY</div><h2>Fleet snapshot</h2></div>
          <span className="card-icon">▥</span>
        </div>
          <div className="stats-grid">
            <div className="stat"><span>DELIVERED</span><strong>{counts.delivered}</strong></div>
            <div className="stat"><span>PENDING</span><strong>{counts.pending}</strong></div>
            <div className="stat"><span>IN PROGRESS</span><strong>{counts.active}</strong></div>
            <div className="stat"><span>AVAILABLE</span><strong>{counts.available}</strong></div>
          </div>
          <div className="selected-driver"><span>SELECTED DRIVER</span>
            {selected ? <strong>{selectedDriver === null ? 'Auto · ' : ''}Driver #{selected.id} is {selected.status.replaceAll('_', ' ')}</strong>
              : <strong>Auto will follow a moving driver when the run starts</strong>}
          </div>
        </section>

        {metrics ? <section className="side-card results-card"><div className="eyebrow">03 / FINAL RESULTS</div>
          <h2>Run complete</h2><div className="result-row"><span>Avg pickup wait</span>
            <strong>{decimal(metrics.mean_order_to_pickup_minutes, ' min')}</strong></div>
          <div className="result-row"><span>P95 pickup wait</span>
            <strong>{decimal(metrics.p95_order_to_pickup_minutes, ' min')}</strong></div>
          <div className="result-row"><span>Avg delivery time</span>
            <strong>{decimal(metrics.mean_order_to_delivery_minutes, ' min')}</strong></div>
          <div className="result-row"><span>Unfinished orders</span>
            <strong>{metrics.unfinished_orders}</strong></div>
          <div className="result-row"><span>Driver utilization</span>
            <strong>{metrics.driver_utilization == null ? '—' : `${(metrics.driver_utilization * 100).toFixed(1)}%`}</strong></div>
          <div className="result-row"><span>Empty travel</span>
            <strong>{decimal(metrics.empty_travel_miles, ' mi')}</strong></div>
        </section> : null}

        <section className="side-card feed-card"><div className="eyebrow">EVENT LOG</div>
          <h2>Recent activity</h2>
          {feed.length ? <div className="feed-list">{feed.map((item, index) => <div className="feed-item" key={`${item.time}-${index}`}>
            <span>{timeLabel(item.time)}</span><p>{item.text}</p>
          </div>)}</div> : <p className="feed-empty">Events will appear here when the run begins.</p>}
        </section>
      </aside>
    </main>
  </div>
}
