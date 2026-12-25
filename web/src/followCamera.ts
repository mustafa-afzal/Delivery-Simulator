import type { Point } from './types'

export function easedHeading(current: number, target: number, deltaSeconds: number): number {
  const difference = Math.atan2(Math.sin(target - current), Math.cos(target - current))
  return current + difference * (1 - Math.exp(-10 * deltaSeconds))
}

export function followCameraTargets(point: Point, heading: number): {
  position: [number, number, number]
  lookAt: [number, number, number]
} {
  const forwardX = Math.sin(heading)
  const forwardZ = Math.cos(heading)
  return {
    position: [point[0] - forwardX * 0.7, 0.72, point[1] - forwardZ * 0.7],
    lookAt: [point[0] + forwardX * 0.45, 0.25, point[1] + forwardZ * 0.45],
  }
}
