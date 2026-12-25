import { useCallback, useEffect, useMemo, useRef, useState } from 'react'
import CityScene from './CityScene'
import { nextAutoDriver } from './driverSelection'
import { milestoneForEvent } from './followMilestones'
import type { FollowMilestone } from './followMilestones'
import type { DriverView, FinalMetrics, OrderView, Point, StreamMessage } from './types'

type Policy = 'oldest_order_greedy' | 'cheapest_pair_greedy' | 'optimal_matching'
type Scenario = 'low' | 'medium' | 'high'
type Connection = 'idle' | 'preparing' | 'live' | 'finished' | 'error'
type Panel = 'configure' | 'fleet' | null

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

export default function App() {
  const [scenario, setScenario] = useState<Scenario>('medium')
  const [policy, setPolicy] = useState<Policy>('optimal_matching')
  const [seed, setSeed] = useState(1)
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
  const [panel, setPanel] = useState<Panel>(null)
  const [driverMenuOpen, setDriverMenuOpen] = useState(false)
  const [comparison, setComparison] = useState<Record<Policy, FinalMetrics> | null>(null)
  const [milestones, setMilestones] = useState<(FollowMilestone & { id: number })[]>([])
  const [displayMinute, setDisplayMinute] = useState(0)
  const socketRef = useRef<WebSocket | null>(null)
  const dialogRef = useRef<HTMLDialogElement | null>(null)
  const driverMenuRef = useRef<HTMLDivElement | null>(null)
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

  useEffect(() => {
    const dialog = dialogRef.current
    if (!dialog) return
    if (panel && !dialog.open) dialog.showModal()
    if (!panel && dialog.open) dialog.close()
  }, [panel])

  useEffect(() => {
    if (!driverMenuOpen) return
    const closeOutside = (event: PointerEvent) => {
      if (!driverMenuRef.current?.contains(event.target as Node)) setDriverMenuOpen(false)
    }
    const closeEscape = (event: KeyboardEvent) => {
      if (event.key === 'Escape') setDriverMenuOpen(false)
    }
    document.addEventListener('pointerdown', closeOutside)
    document.addEventListener('keydown', closeEscape)
    return () => {
      document.removeEventListener('pointerdown', closeOutside)
      document.removeEventListener('keydown', closeEscape)
    }
  }, [driverMenuOpen])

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
    setDriverMenuOpen(false)
    if (!preserveView) setViewMode('overview')
    setMetrics(null)
    setComparison(null)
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
      const run = await response.json() as {
        run_id: string; comparison: Record<Policy, FinalMetrics>
      }
      setPanel(null)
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
          setComparison(run.comparison)
          setConnection('finished')
          setPanel('fleet')
        }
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
  const comparisonRows = comparison
    ? (Object.entries(policyLabels) as [Policy, string][])
    : []
  const maxCompleted = Math.max(1, ...comparisonRows.map(([name]) => comparison![name].completed_orders))
  const maxPickupWait = Math.max(1, ...comparisonRows.map(([name]) =>
    comparison![name].mean_order_to_pickup_minutes ?? 0))

  return <div className="app-shell">
    <main className="simulator" aria-label="Live city simulator">
      <CityScene drivers={drivers} orders={orders} nowMinutes={nowMinutes}
        selectedDriver={activeDriverId} onSelectDriver={setSelectedDriver}
        viewMode={viewMode} />

      <header className="hud-header">
        <div className="brand"><div>
          <strong>Food Delivery Simulator</strong><small>LIVE CITY SIMULATION</small>
        </div></div>
        <div className="hud-actions">
          <span className={`status-dot ${connection}`} />
          <span className="hud-clock">{timeLabel(displayMinute)}</span>
          <button type="button" className="hud-button primary-hud-button"
            onClick={() => setPanel('configure')}>Configure run</button>
          <button type="button" className="hud-button" onClick={() => setPanel('fleet')}>
            Fleet snapshot</button>
        </div>
      </header>

      <div className="hud-view-controls">
        <div className="view-switch" role="group" aria-label="Camera view">
          <button type="button" className={viewMode === 'overview' ? 'active' : ''}
            aria-pressed={viewMode === 'overview'} onClick={() => setViewMode('overview')}>
            ◈ City overview
          </button>
          <button type="button" className={viewMode === 'follow' ? 'active' : ''}
            aria-pressed={viewMode === 'follow'} onClick={() => setViewMode('follow')}>
            ◉ Follow driver
          </button>
        </div>
        {viewMode === 'follow' ? <div className="driver-picker" ref={driverMenuRef}>
          <button type="button" className="driver-picker-trigger" aria-expanded={driverMenuOpen}
            aria-controls="driver-picker-menu" onClick={() => setDriverMenuOpen((open) => !open)}>
            <span>{selectedDriver === null ? 'Auto · moving driver' : `Driver #${selectedDriver}`}</span>
            <span aria-hidden="true">⌄</span>
          </button>
          {driverMenuOpen ? <div className="driver-picker-menu" id="driver-picker-menu"
            aria-label="Driver to follow">
            <button type="button" aria-current={selectedDriver === null}
              onClick={() => { setSelectedDriver(null); setDriverMenuOpen(false) }}>
              Auto · moving driver</button>
            {drivers.map((driver) => <button type="button" key={driver.id}
              aria-current={selectedDriver === driver.id}
              onClick={() => { setSelectedDriver(driver.id); setDriverMenuOpen(false) }}>
              Driver #{driver.id} · {driver.status.replaceAll('_', ' ')}
            </button>)}
          </div> : null}
        </div> : null}
      </div>

      <div className="scene-overlay scene-overlay-top"><span className="live-indicator" />
        {connection === 'live' ? 'PLAYING' : connection === 'finished'
          ? 'RUN COMPLETE' : 'READY TO SIMULATE'}</div>
      {viewMode === 'follow' && milestones.length > 0 ? <div className="milestone-stack"
        role="status" aria-live="polite">
        {milestones.map((item) => <div className={`milestone-toast ${item.kind}`} key={item.id}>
          <span className="milestone-plus">+1</span>
          <span><strong>{item.kind === 'pickup' ? 'ORDER PICKED UP' : 'ORDER DELIVERED'}</strong>
            <small>Driver #{item.driverId} · Order #{item.orderId}</small></span>
        </div>)}
      </div> : null}
      {drivers.length === 0 ? <div className="scene-empty">
        <span className="scene-empty-icon">↗</span>
        <strong>Your city is ready.</strong>
        <span>Choose Configure run to start the simulation.</span>
      </div> : null}
      <div className="scene-overlay scene-overlay-bottom">
        <span><i className="legend-dot available" /> Available</span>
        <span><i className="legend-dot pickup" /> To pickup</span>
        <span><i className="legend-dot delivery" /> Delivering</span>
        <span><i className="legend-dot order" /> Order pickup</span>
        <span><i className="legend-dot dropoff" /> Drop-off</span>
      </div>
      <div className="timeline-bar"><span>00:00</span><div className="progress-track">
        <div className="progress-fill" style={{ width: `${progress}%` }} />
      </div><span>08:00</span></div>
    </main>

    <dialog className="app-dialog" ref={dialogRef} onClose={() => setPanel(null)}
      onClick={(event) => { if (event.target === event.currentTarget) setPanel(null) }}>
      <div className="dialog-heading"><div>
        <div className="eyebrow">{panel === 'configure' ? 'CONTROL CENTER' : 'LIVE TELEMETRY'}</div>
        <h2>{panel === 'configure' ? 'Configure run' : 'Fleet snapshot'}</h2>
      </div><button type="button" className="dialog-close" aria-label="Close panel"
        onClick={() => setPanel(null)}>×</button></div>

      {panel === 'configure' ? <div className="setup-card">
        <label>Demand scenario<select value={scenario}
          onChange={(event) => setScenario(event.target.value as Scenario)}
          disabled={connection === 'live' || connection === 'preparing'}>
          <option value="low">Low · 3 orders/hr</option>
          <option value="medium">Medium · 6 orders/hr</option>
          <option value="high">High · 7 orders/hr</option>
        </select></label>
        <label>Dispatch algorithm<select value={policy}
          onChange={(event) => setPolicy(event.target.value as Policy)}
          disabled={connection === 'live' || connection === 'preparing'}>
          {Object.entries(policyLabels).map(([value, label]) =>
            <option key={value} value={value}>{label}</option>)}
        </select></label>
        <div className="field-row"><label>Seed<select value={seed}
          onChange={(event) => setSeed(Number(event.target.value))}
          disabled={connection === 'live' || connection === 'preparing'}>
          {[1, 2, 3, 4, 5].map((value) => <option key={value} value={value}>{value}</option>)}
        </select></label>
          <label>Fleet size<input type="number" min="1" max="100" value={fleetSize}
            onChange={(event) => setFleetSize(Number(event.target.value))}
            disabled={connection === 'live' || connection === 'preparing'} /></label></div>
        <label>Playback speed<select value={speed}
          onChange={(event) => setSpeed(Number(event.target.value))}
          disabled={connection === 'live' || connection === 'preparing'}>
          <option value={120}>120× · 4 minutes</option>
          <option value={240}>240× · 2 minutes</option>
          <option value={480}>480× · 1 minute</option>
        </select></label>
        <p className="seed-note">The same seed recreates the same starting drivers and orders.</p>
        <button type="button" className="primary-button" onClick={startRun}
          disabled={connection === 'live' || connection === 'preparing'}>
          {connection === 'preparing' ? 'Preparing run…' : '▶  Start simulation'}
        </button>
        {(connection === 'finished' || connection === 'error') ?
          <button type="button" className="text-button" onClick={() => reset()}>Reset view</button> : null}
        {error ? <p className="error-message">{error}</p> : null}
      </div> : null}

      {panel === 'fleet' ? <div className="fleet-panel">
        <div className="stats-grid">
          <div className="stat"><span>DELIVERED</span><strong>{counts.delivered}</strong></div>
          <div className="stat"><span>PENDING</span><strong>{counts.pending}</strong></div>
          <div className="stat"><span>IN PROGRESS</span><strong>{counts.active}</strong></div>
          <div className="stat"><span>AVAILABLE</span><strong>{counts.available}</strong></div>
        </div>
        <div className="selected-driver"><span>FOLLOWED DRIVER</span>
          <strong>{selected ? `Driver #${selected.id} · ${selected.status.replaceAll('_', ' ')}`
            : 'No driver selected yet'}</strong>
        </div>
        {metrics ? <section className="results-card"><div className="eyebrow">FINAL RESULTS</div>
          <h3>Run complete</h3>
          <div className="result-row"><span>Avg pickup wait</span>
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
        {comparison ? <section className="comparison-section">
          <div className="eyebrow">SAME SEED · SAME ORDERS · SAME ROAD GRID</div>
          <h3>Policy comparison</h3>
          <p>One eight-hour scenario, replayed independently for each policy.</p>
          <h4>Orders completed <small>higher is better</small></h4>
          {comparisonRows.map(([name, label]) => <div className="bar-row" key={name}>
            <span>{label}</span><div className="bar-track"><div className="bar-fill"
              style={{ width: `${comparison[name].completed_orders / maxCompleted * 100}%` }} /></div>
            <strong>{comparison[name].completed_orders}</strong>
          </div>)}
          <h4>Average pickup wait <small>lower is better</small></h4>
          {comparisonRows.map(([name, label]) => <div className="bar-row" key={name}>
            <span>{label}</span><div className="bar-track"><div className="bar-fill wait"
              style={{ width: `${(comparison[name].mean_order_to_pickup_minutes ?? 0) / maxPickupWait * 100}%` }} /></div>
            <strong>{decimal(comparison[name].mean_order_to_pickup_minutes, ' min')}</strong>
          </div>)}
          <div className="comparison-details">{comparisonRows.map(([name, label]) =>
            <div className="policy-detail" key={name}>
              <h4>{label}</h4>
              <div className="detail-grid">
                <span>P95 pickup <strong>{decimal(comparison[name].p95_order_to_pickup_minutes, ' min')}</strong></span>
                <span>Avg delivery <strong>{decimal(comparison[name].mean_order_to_delivery_minutes, ' min')}</strong></span>
                <span>Unfinished <strong>{comparison[name].unfinished_orders}</strong></span>
                <span>Utilization <strong>{comparison[name].driver_utilization == null ? '—' :
                  `${(comparison[name].driver_utilization * 100).toFixed(1)}%`}</strong></span>
                <span>Empty travel <strong>{decimal(comparison[name].empty_travel_miles, ' mi')}</strong></span>
                <span>Dispatch time <strong>{decimal(comparison[name].policy_runtime_ms, ' ms')}</strong></span>
              </div>
            </div>)}
          </div>
          <p className="comparison-note">A missing wait means no order was picked up. Matching minimizes each dispatch snapshot, not the entire run.</p>
        </section> : <p className="feed-empty">Run a simulation to compare all three policies.</p>}
      </div> : null}
    </dialog>
  </div>
}
