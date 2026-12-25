import assert from 'node:assert/strict'
import test from 'node:test'
import { makeBuildings, makeRoadDashes } from '../src/cityLayout.ts'

test('building details are varied, repeatable, and stay inside their blocks', () => {
  const buildings = makeBuildings()
  assert.deepEqual(buildings, makeBuildings())
  assert.ok(new Set(buildings.map((building) => building.height.toFixed(2))).size > 5)
  assert.ok(new Set(buildings.map((building) => building.roof)).size > 1)
  assert.ok(buildings.every((building) =>
    building.width <= 0.46 && building.depth <= 0.46
    && building.windowRows >= 1 && building.windowRows <= 3
    && building.litWindows.length === building.windowRows * 4))
})

test('center dashes stay between intersections on the road grid', () => {
  const dashes = makeRoadDashes()
  assert.ok(dashes.length > 0)
  assert.ok(dashes.every((dash) => {
    const alongRoad = dash.horizontal ? dash.x : dash.z
    const acrossRoad = dash.horizontal ? dash.z : dash.x
    const fraction = alongRoad - Math.floor(alongRoad)
    return Number.isInteger(acrossRoad) && fraction >= 0.3 && fraction <= 0.7
  }))
})
