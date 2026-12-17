import { describe, expect, it } from 'vitest'

import { zoomFlight } from './zoomFlight.js'

describe('shared camera speed', () => {
  it('holds the same cruise speed and spends longer reaching Neptune', () => {
    const b = zoomFlight(0.0325, 24.8)
    const earth = zoomFlight(0.0325, 12080)
    expect(earth.duration - b.duration).toBeCloseTo(Math.log2(12080 / 24.8) * 250)
    for (const flight of [b, earth]) {
      expect(flight.radiusAt(0)).toBe(0.0325)
      expect(flight.radiusAt(1250) / flight.radiusAt(1000)).toBeCloseTo(2)
      expect(flight.radiusAt(1500) / flight.radiusAt(500)).toBeCloseTo(16)
    }
    expect(earth.radiusAt(earth.duration)).toBe(12080)
    expect(b.radiusAt(b.duration)).toBe(24.8)
  })
  it('can zoom inward, rotate in place, and finish after a delayed frame', () => {
    const inward = zoomFlight(4096, 1)
    expect(inward.radiusAt(750) / inward.radiusAt(500)).toBeCloseTo(0.5)
    expect(inward.radiusAt(9000)).toBe(1)
    expect(zoomFlight(3, 3).radiusAt(300)).toBe(3)
  })
})
