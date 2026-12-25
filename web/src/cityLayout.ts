export type BuildingSpec = {
  x: number
  z: number
  width: number
  depth: number
  height: number
  shade: string
  roof: 'cap' | 'unit' | 'tower'
  windowRows: number
  litWindows: boolean[]
}

export type RoadDash = { x: number; z: number; horizontal: boolean }

function variation(x: number, z: number, salt: number): number {
  const value = Math.sin(x * 91.17 + z * 37.31 + salt * 13.43) * 1000
  return value - Math.floor(value)
}

export function makeBuildings(size = 10): BuildingSpec[] {
  const shades = ['#444157', '#555166', '#4b5261', '#5d5363', '#4a5962', '#65585d']
  const buildings: BuildingSpec[] = []
  for (let x = 0; x < size; x++) {
    for (let z = 0; z < size; z++) {
      if (variation(x, z, 0) < 0.16) continue
      const height = 0.42 + variation(x, z, 1) * 1.5
      const width = 0.34 + variation(x, z, 2) * 0.12
      const depth = 0.34 + variation(x, z, 3) * 0.12
      const windowRows = Math.min(3, Math.max(1, Math.floor((height - 0.18) / 0.22)))
      const litWindows = Array.from({ length: windowRows * 4 }, (_, index) =>
        variation(x, z, 10 + index) > 0.65)
      buildings.push({
        x: x + 0.5, z: z + 0.5, width, depth, height,
        shade: shades[Math.floor(variation(x, z, 4) * shades.length)],
        roof: (['cap', 'unit', 'tower'] as const)[Math.floor(variation(x, z, 5) * 3)],
        windowRows, litWindows,
      })
    }
  }
  return buildings
}

export function makeRoadDashes(size = 10): RoadDash[] {
  const dashes: RoadDash[] = []
  for (let line = 0; line <= size; line++) {
    for (let block = 0; block < size; block++) {
      for (const offset of [0.32, 0.5, 0.68]) {
        dashes.push({ x: line, z: block + offset, horizontal: false })
        dashes.push({ x: block + offset, z: line, horizontal: true })
      }
    }
  }
  return dashes
}
