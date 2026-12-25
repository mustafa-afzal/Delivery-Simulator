import assert from 'node:assert/strict'
import test from 'node:test'
import { nextAutoDriver } from '../src/driverSelection.ts'

const moving = (id) => ({ id, status: 'to_pickup', leg: { waypoints: [[0, 0], [1, 0]] } })
const idle = (id) => ({ id, status: 'available' })

test('auto follow keeps its moving driver and switches when that driver stops', () => {
  assert.equal(nextAutoDriver([moving(1), moving(2)], 1), 1)
  assert.equal(nextAutoDriver([idle(1), moving(2)], 1), 2)
})

test('auto follow waits on its current driver when none are moving', () => {
  assert.equal(nextAutoDriver([idle(1), idle(2)], 2), 2)
  assert.equal(nextAutoDriver([idle(1), idle(2)], null), 1)
  assert.equal(nextAutoDriver([], 1), null)
})
