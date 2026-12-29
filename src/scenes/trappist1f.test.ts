import { readFileSync } from 'node:fs'
import { createRequire } from 'node:module'
import jpeg from 'jpeg-js'
import { MathUtils } from 'three'
import { expect, it } from 'vitest'
import { getSceneDefinition } from './sceneCatalog.js'

const { PNG } = createRequire(import.meta.url)('pngjs')
const planet = getSceneDefinition('trappist-1')!.bodies.find((body) => body.id === 'f')!
const { appearance } = planet.style
const { surface } = appearance

it('frames The Offset at 52° phase without rotating the ice in the fixed frame', () => {
  expect(planet.bodyFixedFrame).toBe('TRAPPIST1_F_FIXED')
  expect(planet.style.radiusKm).toBe(6664)
  expect(MathUtils.radToDeg(planet.focusLongitudeRad!)).toBeCloseTo(-0.145916 - 52, 6)
  expect(appearance.textureLongitudeOffsetRad).toBeUndefined()
  expect(appearance.clouds).toBeUndefined()
  expect(appearance.water).toBeUndefined()
  expect(appearance.wet).toBeUndefined()
  expect(surface).toMatchObject({
    color: '#a4b5c8',
    highDetail: true,
    texture: { url: 'static/textures/planets/trappist-1f-albedo-4k.jpg', color: '#badbff' },
    normalTexture: { url: 'static/textures/planets/trappist-1f-normal-2k.jpg' },
    normalScale: 2,
    roughnessTexture: { url: 'static/textures/planets/trappist-1f-roughness-2k.png' },
    roughness: 1,
    nightAlbedo: 0.04,
    terminatorTwilight: 0.19,
    twilightBelowHorizon: 0.12,
  })
  expect(planet.research?.artworkLabel).toBe('Imagined surface')
  expect(planet.research?.interpretation).toContain('The Offset')
})

it('keeps both white plates west of the smoother refrozen step and the rocky islands', () => {
  const albedo = jpeg.decode(readFileSync('public/' + surface.texture!.url), { useTArray: true })
  const normal = jpeg.decode(readFileSync('public/' + surface.normalTexture!.url), { useTArray: true })
  const roughness = PNG.sync.read(readFileSync('public/' + surface.roughnessTexture!.url))
  expect([albedo.width, albedo.height]).toEqual([4096, 2048])
  for (const image of [normal, roughness]) expect([image.width, image.height]).toEqual([2048, 1024])

  // Sample the green channel at O2c landmarks in physical east longitude and north latitude.
  const sample = (image: typeof albedo, east: number, north: number) => {
    const x = Math.floor(image.width * (0.5 + east / 360))
    const y = Math.floor(image.height * (0.5 - north / 180))
    return image.data[4 * (x + y * image.width) + 1]
  }
  const plain = sample(albedo, -51.5, -23.5)
  expect(sample(albedo, -46.5, 9)).toBeGreaterThan(plain + 10)
  expect(sample(albedo, -49.5, 4.5)).toBeGreaterThan(plain + 10)
  expect(sample(albedo, -43.5, 5)).toBeLessThan(120)
  expect(sample(albedo, -40.5, 0)).toBeLessThan(90)
  expect(sample(roughness, -43.5, 5)).toBeLessThan(sample(roughness, -40.5, 0) - 40)
}, 15000)
