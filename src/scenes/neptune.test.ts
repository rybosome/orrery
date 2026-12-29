import { createHash } from 'node:crypto'
import { readFileSync } from 'node:fs'
import { createRequire } from 'node:module'
import { expect, it } from 'vitest'

import { SOL_SCENE } from './sol.js'

const { PNG } = createRequire(import.meta.url)('pngjs')
const planet = SOL_SCENE.bodies.find((body) => body.id === 'NEPTUNE')!
const { giantClouds, figure, surface, rings, textureLongitudeOffsetRad } = planet.style.appearance

it('anchors the August 1989 weather to the physical Neptune without steering the focus camera', () => {
  expect(planet.body).toBe(8)
  expect(planet.naifIds).toEqual({ body: 899, barycenter: 8 })
  expect(planet.bodyFixedFrame).toBe('IAU_NEPTUNE')
  expect(planet.style.radiusKm).toBe(24622)
  expect(figure).toEqual({ meanRadiusKm: 24622, equatorialRadiusKm: 24764, polarRadiusKm: 24341 })
  expect(planet.focusLongitudeRad).toBeUndefined()
  expect(textureLongitudeOffsetRad).toBeUndefined()
  expect(planet.daylightPhaseDeg).toBe(40)
  expect(rings).toBeUndefined()
  expect(surface.texture).toBeUndefined()
  expect(giantClouds?.profile).toBe('neptune')
  expect(giantClouds?.colorScale).toBe(0.68)
  expect(planet.research?.artworkLabel).toContain('14 August 1989')
})

it('decodes the approved pairs with the two ovals and the southern streamer in register', () => {
  const { maps } = JSON.parse(readFileSync('tools/planet-art/neptune/manifest.json', 'utf8'))
  for (const tier of ['preview', 'medium', 'full'] as const) {
    for (const field of ['color', 'optics'] as const) {
      const file = readFileSync('public/' + giantClouds!.maps[tier]![field])
      const record = maps[tier + '/' + field + '.png']
      expect(createHash('sha256').update(file).digest('hex')).toBe(record.sha256)
      const { width, height, data } = PNG.sync.read(file)
      expect([width, height]).toEqual([record.width, record.height])
      // East-positive longitude. The first row is north, the first column is at the antimeridian.
      const red = (east: number, latitude: number): number => {
        const x = Math.floor((((east + 180) % 360) / 360) * width)
        const y = Math.floor(((90 - latitude) / 180) * height)
        return data[4 * (y * width + x)]
      }
      if (field === 'color') {
        expect(red(90, -22)).toBeLessThan(red(270, -22) - 40)
        expect(red(263, -54)).toBeLessThan(150)
      } else {
        expect(red(83, -29)).toBeGreaterThan(100)
        expect(red(83, -29)).toBeGreaterThan(red(297, -30))
        expect(red(297, -30)).toBeGreaterThan(20)
      }
    }
  }
}, 15000)
