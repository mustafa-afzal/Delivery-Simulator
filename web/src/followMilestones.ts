import type { StreamMessage } from './types'

export type FollowMilestone = {
  kind: 'pickup' | 'delivery'
  driverId: number
  orderId: number
}

export function milestoneForEvent(message: StreamMessage, followedDriverId: number | null,
  viewMode: 'overview' | 'follow'): FollowMilestone | null {
  if (viewMode !== 'follow' || followedDriverId === null
    || message.data.driver_id !== followedDriverId) return null
  if (message.type === 'order_picked_up') {
    return { kind: 'pickup', driverId: followedDriverId, orderId: message.data.order_id as number }
  }
  if (message.type === 'order_delivered') {
    return { kind: 'delivery', driverId: followedDriverId, orderId: message.data.order_id as number }
  }
  return null
}
