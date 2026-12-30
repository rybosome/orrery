import { readFileSync } from 'node:fs'
import jpeg from 'jpeg-js'
import { MathUtils } from 'three'
import { expect, it } from 'vitest'
import { getSceneDefinition } from './sceneCatalog.js'

const planet = getSceneDefinition('trappist-1')!.bodies.find((body) => body.id === 'h')!
const { appearance } = planet.style
const { surface } = appearance

it('frames The Missing Rim at 52° phase with a clear limb in the physical frame of h', () => {
  expect(planet.bodyFixedFrame).toBe('TRAPPIST1_H_FIXED')
  expect(planet.style.radiusKm).toBe(4817)
  expect(MathUtils.radToDeg(planet.focusLongitudeRad!)).toBeCloseTo(-0.32373589 - 52, 6)
  expect(appearance.textureLongitudeOffsetRad).toBeUndefined()
  expect(appearance.clouds).toBeUndefined()
  expect(appearance.water).toBeUndefined()
  expect(appearance.wet).toBeUndefined()
  expect(surface).toMatchObject({
    color: '#c6cdd6',
    highDetail: true,
    texture: { url: 'static/textures/planets/trappist-1h-albedo-4k.jpg', color: '#cee5ff' },
    normalTexture: { url: 'static/textures/planets/trappist-1h-normal-2k.jpg' },
    normalScale: 1.75,
    roughnessTexture: { url: 'static/textures/planets/trappist-1h-roughness-2k.jpg' },
    roughness: 1,
    nightAlbedo: 0.04,
    terminatorTwilight: 0.1,
    twilightBelowHorizon: 0.015,
  })
  expect(planet.research?.artworkLabel).toBe('Imagined surface')
  expect(planet.research?.interpretation).toContain('The Missing Rim')
})

it('keeps the gap between two northern outcrops, the eastern cut and three groups of frost', () => {
  const decode = (url: string | undefined) => {
    if (!url) throw new Error('Missing texture URL for h')
    return jpeg.decode(readFileSync('public/' + url), { useTArray: true })
  }
  const albedo = decode(surface.texture?.url)
  const normal = decode(surface.normalTexture?.url)
  const roughness = decode(surface.roughnessTexture?.url)
  expect([albedo.width, albedo.height]).toEqual([4096, 2048])
  for (const image of [normal, roughness]) expect([image.width, image.height]).toEqual([2048, 1024])

  // Compare the green channel at fixed body coordinates, in degrees east and north.
  const sample = (image: typeof albedo, east: number, north: number) => {
    const x = Math.floor(image.width * (0.5 + east / 360))
    const y = Math.floor(image.height * (0.5 - north / 180))
    return image.data[4 * (x + y * image.width) + 1]
  }
  const gap = sample(albedo, -54, 20)
  expect(sample(albedo, -56.63, 20.02)).toBeGreaterThan(gap + 10)
  expect(sample(albedo, -51.5, 19.64)).toBeGreaterThan(gap + 10)
  const wall = sample(albedo, -45, 1)
  expect(wall).toBeGreaterThan(sample(albedo, -52, 0) + 25) // old floor
  expect(wall).toBeGreaterThan(sample(albedo, -42, 1) + 15) // younger basin

  expect(sample(albedo, -79.83, 9.55)).toBeGreaterThan(160)
  expect(sample(albedo, -84.95, -1.12)).toBeGreaterThan(150)
  expect(sample(albedo, -83.09, -10.39)).toBeGreaterThan(145)
  expect(sample(albedo, -83.92, 0.5)).toBeLessThan(70) // bare shelf in the middle hollow
  expect(sample(roughness, -84.95, -1.12)).toBeLessThan(sample(roughness, -83.92, 0.5) - 10)
}, 15000)
