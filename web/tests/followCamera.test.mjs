import assert from 'node:assert/strict'
import test from 'node:test'
import { easedHeading, followCameraTargets } from '../src/followCamera.ts'

test('a right-angle turn changes heading gradually without moving the car', () => {
  const firstFrame = easedHeading(0, Math.PI / 2, 1 / 60)
  assert.ok(firstFrame > 0 && firstFrame < Math.PI / 2)
  assert.equal(easedHeading(0, Math.PI / 2, 0), 0)
  assert.deepEqual(followCameraTargets([4, 2], 0).position, [4, 0.72, 1.3])
})

test('camera stays behind and looks ahead after a turn', () => {
  const target = followCameraTargets([4, 2], Math.PI / 2)
  assert.ok(target.position[0] < 4)
  assert.ok(target.lookAt[0] > 4)
  assert.equal(target.position[1], 0.72)
})
