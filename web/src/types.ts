export type Point = [number, number]

export type Leg = {
  from: Point
  to: Point
  waypoints: Point[]
  startTime: number
  arrivalTime: number
  phase: 'to_pickup' | 'to_dropoff'
}

export type DriverView = {
  id: number
  position: Point
  status: 'available' | 'to_pickup' | 'to_dropoff'
  orderId?: number
  leg?: Leg
}

export type OrderView = {
  id: number
  pickup: Point
  dropoff: Point
  status: 'pending' | 'assigned' | 'picked_up' | 'delivered'
}

export type FinalMetrics = {
  mean_order_to_pickup_minutes: number | null
  p95_order_to_pickup_minutes: number | null
  mean_order_to_delivery_minutes: number | null
  p95_order_to_delivery_minutes: number | null
  completed_orders: number
  unfinished_orders: number
  driver_utilization: number | null
  empty_travel_miles: number
  policy_runtime_ms: number
}

export type StreamMessage = {
  type: string
  sim_time_minutes: number
  sequence: number
  data: Record<string, unknown>
}
