import type { DriverView } from './types'

export function nextAutoDriver(drivers: DriverView[], currentId: number | null): number | null {
  const moving = drivers.filter((driver) => driver.leg !== undefined && driver.status !== 'available')
  if (moving.some((driver) => driver.id === currentId)) return currentId
  if (moving.length > 0) return moving[0].id
  if (drivers.some((driver) => driver.id === currentId)) return currentId
  return drivers[0]?.id ?? null
}
