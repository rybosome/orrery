import { createHash } from 'node:crypto'
import { readFileSync } from 'node:fs'
import { createRequire } from 'node:module'
import { expect, it } from 'vitest'

import { SOL_SCENE } from './sol.js'

const { PNG } = createRequire(import.meta.url)('pngjs')
const planet = SOL_SCENE.bodies.find((body) => body.id === 'URANUS')!
const { figure, rings, surface, uranusWeather } = planet.style.appearance

it('keeps the November weather on the oblate figure and preserves Sol’s ring framing', () => {
  expect(planet.body).toBe(7)
  expect(planet.naifIds).toEqual({ body: 799, barycenter: 7 })
  expect(planet.bodyFixedFrame).toBe('IAU_URANUS')
  expect(figure).toEqual({ meanRadiusKm: 25362, equatorialRadiusKm: 25559, polarRadiusKm: 24973 })
  // The focus bounds stay fixed while Epsilon can reach beyond 51,500 km.
  expect(rings!.innerRadiusRatio * planet.style.radiusKm).toBeCloseTo(41500)
  expect(rings!.outerRadiusRatio * planet.style.radiusKm).toBeCloseTo(51500)
  expect(rings!.textureUrl).toBe('static/textures/planets/uranus-ring-coverage.png')
  expect(surface.texture).toBeUndefined()
  expect(planet.focusLongitudeRad).toBeUndefined()
})

it('decodes the approved fields with both clouds north of the equator on opposite sides of the seam', () => {
  const { textures } = JSON.parse(readFileSync('tools/planet-art/uranus/manifest.json', 'utf8'))
  for (const tier of ['preview', 'medium', 'full'] as const) {
    const { width, height, data } = PNG.sync.read(readFileSync('public/' + uranusWeather![tier]))
    expect([width, height]).toEqual([textures[tier].width, textures[tier].height])
    expect(createHash('sha256').update(data).digest('hex')).toBe(textures[tier].decoded)
    // Blue is cloud density. The first row is north and longitude increases eastward.
    function cloud(east: number, north: number) {
      const x = Math.floor((((east + 180) % 360) / 360) * width)
      const y = Math.floor(((90 - north) / 180) * height)
      return data[4 * (y * width + x) + 2]
    }
    for (const [east, north] of [
      [164, 41.5],
      [188, 34],
    ]) {
      expect(cloud(east, north)).toBeGreaterThan(100)
      expect(cloud(east, -north)).toBe(0)
      // The preview filter picks up one level from the tail of the adjacent cloud.
      expect(cloud(-east, north)).toBeLessThanOrEqual(1)
    }
  }
})
