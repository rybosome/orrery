import { readFileSync } from 'node:fs'
import jpeg from 'jpeg-js'
import { expect, it } from 'vitest'

import { SOL_SCENE } from './sol.js'

const planet = SOL_SCENE.bodies.find((body) => body.id === 'JUPITER')!

it('keeps the real Jupiter frame and scale under the June 2019 weather', () => {
  expect(planet.body).toBe(5)
  expect(planet.naifIds).toEqual({ body: 599, barycenter: 5 })
  expect(planet.bodyFixedFrame).toBe('IAU_JUPITER')
  expect(planet.style.radiusKm).toBe(69911)
  expect(planet.style.appearance.figure).toEqual({
    equatorialRadiusKm: 71492,
    polarRadiusKm: 66854,
    meanRadiusKm: 69911,
  })
  expect(planet.focusLongitudeRad).toBeUndefined()
  expect(planet.style.appearance.textureLongitudeOffsetRad).toBeUndefined()
  expect(planet.research?.artworkLabel).toContain('June 2019')
  expect(planet.style.appearance.surface.texture).toBeUndefined()
  expect(SOL_SCENE.bodies.filter((body) => body.style.appearance.giantClouds).map((body) => body.id)).toEqual([
    'JUPITER',
    'SATURN',
    'NEPTUNE',
  ])
})

it('ships aligned startup fields, shared optics and two stacked 2:1 surveys', () => {
  const clouds = planet.style.appearance.giantClouds!
  expect(clouds.colorScale).toBe(1.2)
  const { preview, medium, full } = clouds.maps
  expect(full!.optics).toBe(medium!.optics)
  expect(preview.wake).toBeUndefined()
  expect(medium!.wake).toBeUndefined()
  for (const [file, width, height] of [
    [preview.color, 256, 128],
    [preview.optics, 256, 128],
    [medium!.color, 2048, 1024],
    [medium!.optics, 2048, 1024],
    [full!.color, 4096, 2048],
    [full!.wake!, 2048, 2048],
  ] as const) {
    const data = readFileSync('public/' + file)
    const image = jpeg.decode(data, { useTArray: true })
    expect([image.width, image.height]).toEqual([width, height])
  }
}, 15000)
