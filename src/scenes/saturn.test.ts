import { readFileSync } from 'node:fs'
import { createRequire } from 'node:module'
import jpeg from 'jpeg-js'
import { expect, it } from 'vitest'
import { SOL_SCENE } from './sol.js'

const { PNG } = createRequire(import.meta.url)('pngjs')
const planet = SOL_SCENE.bodies.find((body) => body.id === 'SATURN')!
const { figure, rings, surface, giantClouds } = planet.style.appearance

it('registers the August 2025 fields on the physical figure at the system barycenter', () => {
  expect(planet.body).toBe(6)
  expect(planet.naifIds).toEqual({ body: 699, barycenter: 6 })
  expect(planet.bodyFixedFrame).toBe('IAU_SATURN')
  expect(figure).toEqual({ meanRadiusKm: 58232, equatorialRadiusKm: 60268, polarRadiusKm: 54364 })
  expect(planet.style.radiusKm).toBe(58232)
  expect(rings!.innerRadiusRatio * 58232).toBeCloseTo(74491)
  expect(rings!.outerRadiusRatio * 58232).toBeCloseTo(136770)
  expect(planet.focusLongitudeRad).toBeUndefined()
  expect(planet.research?.artworkLabel).toContain('August 2025')
  expect(surface.texture).toBeUndefined()
  // The approved Sol limb uses the standard 192-segment oblate mesh.
  expect(surface.highDetail).toBeFalsy()
  expect(giantClouds!.colorScale).toBe(1.2)
})

it('ships three complete groups and resolves the Encke gap between opaque slant paths', () => {
  for (const [level, color, optics, width] of [
    ['preview', 512, 256, 256],
    ['medium', 2048, 1024, 2048],
    ['full', 4096, 2048, 8192],
  ] as const) {
    const maps = giantClouds!.maps[level]!
    for (const [key, w] of [
      ['color', color],
      ['optics', optics],
    ] as const) {
      const image = jpeg.decode(readFileSync('public/' + maps[key]), { useTArray: true })
      expect([image.width, image.height]).toEqual([w, w / 2])
    }
    const table = PNG.sync.read(readFileSync('public/' + maps.beam))
    expect([table.width, table.height]).toEqual([width, 68])
    if (level !== 'full') continue
    // Row 31 is normal incidence. Row 16 is about four degrees above the plane.
    const beam = (radius: number, row: number): number =>
      table.data[4 * (width * row + Math.floor(((radius - 66500) * width) / 75000))]
    expect(beam(82500, 31)).toBeGreaterThan(220)
    expect(beam(82500, 16)).toBeLessThan(100)
    expect(beam(108000, 31)).toBeLessThan(12)
    expect(beam(119800, 31)).toBeGreaterThan(220)
    for (const edge of [133423, 133745]) {
      const sign = edge === 133423 ? 1 : -1
      expect(beam(edge - sign * 25, 16)).toBeLessThan(25)
      expect(beam(edge + sign * 40, 16)).toBeGreaterThan(200)
    }
    expect(beam(140224, 16)).toBeLessThan(60)
    expect(beam(141450, 16)).toBe(255)
  }
}, 15000)
