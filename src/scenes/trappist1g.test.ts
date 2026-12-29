import { readFileSync } from 'node:fs'
import { createRequire } from 'node:module'
import jpeg from 'jpeg-js'
import { MathUtils } from 'three'
import { expect, it } from 'vitest'
import { getSceneDefinition } from './sceneCatalog.js'

const { PNG } = createRequire(import.meta.url)('pngjs')
const planet = getSceneDefinition('trappist-1')!.bodies.find((body) => body.id === 'g')!
const { appearance } = planet.style
const { surface } = appearance

it('frames The Comb at 52° phase in the physical longitude frame of g', () => {
  expect(planet.bodyFixedFrame).toBe('TRAPPIST1_G_FIXED')
  expect(planet.style.radiusKm).toBe(7204)
  expect(MathUtils.radToDeg(planet.focusLongitudeRad!)).toBeCloseTo(1.08968 - 52, 6)
  expect(appearance.textureLongitudeOffsetRad).toBeUndefined()
  expect(appearance.clouds).toBeUndefined()
  expect(appearance.water).toBeUndefined()
  expect(appearance.wet).toBeUndefined()
  expect(surface).toMatchObject({
    color: '#9cabb7',
    highDetail: true,
    texture: { url: 'static/textures/planets/trappist-1g-albedo-4k.jpg', color: '#c6e5ff' },
    normalTexture: { url: 'static/textures/planets/trappist-1g-normal-2k.jpg' },
    normalScale: 2,
    roughnessTexture: { url: 'static/textures/planets/trappist-1g-roughness-2k.png' },
    roughness: 1,
    nightAlbedo: 0.04,
    terminatorTwilight: 0.19,
    twilightBelowHorizon: 0.12,
  })
  expect(planet.research?.artworkLabel).toBe('Imagined surface')
  expect(planet.research?.interpretation).toContain('The Comb')
})

it('keeps the hook exposed between two glaciers with a pale gap below its tip', () => {
  const albedo = jpeg.decode(readFileSync('public/' + surface.texture!.url), { useTArray: true })
  const normal = jpeg.decode(readFileSync('public/' + surface.normalTexture!.url), { useTArray: true })
  const roughness = PNG.sync.read(readFileSync('public/' + surface.roughnessTexture!.url))
  expect([albedo.width, albedo.height]).toEqual([4096, 2048])
  for (const image of [normal, roughness]) expect([image.width, image.height]).toEqual([2048, 1024])

  // Green channel at C3b landmarks, in degrees east and north.
  const sample = (image: typeof albedo, east: number, north: number) => {
    const x = Math.floor(image.width * (0.5 + east / 360))
    const y = Math.floor(image.height * (0.5 - north / 180))
    return image.data[4 * (x + y * image.width) + 1]
  }
  expect(sample(albedo, -43.9, 15.2)).toBeLessThan(110) // divide
  expect(sample(albedo, -78, -13.3)).toBeLessThan(110) // hook
  expect(sample(albedo, -83.8, -12.6)).toBeGreaterThan(190)
  expect(sample(albedo, -75.8, -13.2)).toBeGreaterThan(190)
  expect(sample(albedo, -77.9, -15.4)).toBeGreaterThan(200) // ice below the tip
  expect(sample(albedo, -57.4, -17.7)).toBeLessThan(110) // isolated summit
  const fan = sample(albedo, -73.1, -20.6)
  expect(fan).toBeGreaterThan(175)
  expect(fan).toBeLessThan(sample(albedo, -33.4, 37.8) - 15)
  expect(sample(roughness, -78, -13.3)).toBeGreaterThan(sample(roughness, -73.1, -20.6) + 25)
}, 15000)
