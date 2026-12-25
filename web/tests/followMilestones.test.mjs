import assert from 'node:assert/strict'
import test from 'node:test'
import { milestoneForEvent } from '../src/followMilestones.ts'

const event = (type, driverId = 2) => ({
  type, sim_time_minutes: 5, sequence: 10,
  data: { driver_id: driverId, order_id: 7 },
})

test('followed driver pickup and delivery create the matching milestone', () => {
  assert.deepEqual(milestoneForEvent(event('order_picked_up'), 2, 'follow'),
    { kind: 'pickup', driverId: 2, orderId: 7 })
  assert.deepEqual(milestoneForEvent(event('order_delivered'), 2, 'follow'),
    { kind: 'delivery', driverId: 2, orderId: 7 })
})

test('other drivers, unrelated events, and city overview do not create a milestone', () => {
  assert.equal(milestoneForEvent(event('order_picked_up', 3), 2, 'follow'), null)
  assert.equal(milestoneForEvent(event('driver_assigned'), 2, 'follow'), null)
  assert.equal(milestoneForEvent(event('order_delivered'), 2, 'overview'), null)
  assert.equal(milestoneForEvent(event('order_delivered'), null, 'follow'), null)
})
