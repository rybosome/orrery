import { readFileSync } from 'node:fs'

import { describe, expect, it } from 'vitest'

import { createSceneCatalog, DEFAULT_SCENE, getSceneDefinition } from './sceneCatalog.js'
import { validateSceneDefinition, type SceneDefinition } from './sceneDefinition.js'
import { SOL_SCENE } from './sol.js'

describe('authored scene definitions', () => {
  it('registers the released scenes and keeps Sol as the default', () => {
    expect(getSceneDefinition('sol')).toBe(DEFAULT_SCENE)
    expect(getSceneDefinition('trappist-1')?.bodies.map((body) => body.id)).toEqual([
      'star',
      'b',
      'c',
      'd',
      'e',
      'f',
      'g',
      'h',
    ])
    expect(() => createSceneCatalog([SOL_SCENE, SOL_SCENE])).toThrow('Duplicate scene ID')
  })

  it('uses two emitters and three planets with the published Kepler-47 radii', () => {
    const { bodies, primaryLight, coordinates } = getSceneDefinition('kepler-47')!
    expect(primaryLight.bodyId).toBe('star-a')
    expect(bodies.map(({ id, kind, style }) => [id, kind, style.radiusKm, Boolean(style.appearance.emission)])).toEqual(
      [
        ['star-a', 'star', 0.936 * 695700, true],
        ['star-b', 'star', 0.338 * 695700, true],
        ['planet-b', 'planet', 3.05 * 6378.1, false],
        ['planet-d', 'planet', 7.04 * 6378.1, false],
        ['planet-c', 'planet', 4.65 * 6378.1, false],
      ],
    )
    for (const body of bodies) {
      expect(body.bodyFixedFrame).toBeUndefined()
      expect(body.orbitGuide?.center).toBe(coordinates.observer)
      expect(body.orbitGuide?.periodSec).toBeUndefined()
    }
  })

  it('keeps physical body IDs, SPICE targets, and frames distinct', () => {
    expect(SOL_SCENE.bodies.find((body) => body.id === 'JUPITER')).toMatchObject({
      body: 5,
      naifIds: { body: 599 },
      bodyFixedFrame: 'IAU_JUPITER',
      style: { label: 'Jupiter' },
    })
  })

  it.each([
    { id: 'b', radiusKm: 7119, longitude: -53, normalScale: 1.7, tint: '#ffffff' },
    { id: 'c', radiusKm: 6995, longitude: -39, normalScale: 1.75, tint: '#ffffff' },
    { id: 'd', radiusKm: 5026, longitude: -46.124, normalScale: 1.6, tint: '#c6e2ff' },
  ])('centers the approved atlas view on TRAPPIST-1 $id', ({ id, radiusKm, longitude, normalScale, tint }) => {
    const body = getSceneDefinition('trappist-1')!.bodies.find((body) => body.id === id)!
    expect(body.style.radiusKm).toBe(radiusKm)
    expect(body.focusLongitudeRad).toBeCloseTo((longitude * Math.PI) / 180, 8)
    expect(body.style.appearance.textureLongitudeOffsetRad! - Math.PI / 2).toBeCloseTo(body.focusLongitudeRad!, 8)
    const prefix = `static/textures/planets/trappist-1${id}`
    expect(body.style.appearance.surface).toMatchObject({
      highDetail: true,
      texture: { url: `${prefix}-albedo-4k.jpg`, color: tint },
      normalTexture: { url: `${prefix}-normal-4k.jpg` },
      normalScale,
      roughnessTexture: { url: `${prefix}-roughness-4k.png` },
      roughness: 1,
      nightAlbedo: 0.04,
      terminatorTwilight: 0.12,
    })
  })

  it('uses the tilted Venus portrait and keeps all four giant portraits unchanged', () => {
    const portraits = SOL_SCENE.bodies.filter((b) => b.daylightPhaseDeg != null)
    expect(portraits.map((b) => b.id)).toEqual(['VENUS', 'JUPITER', 'SATURN', 'URANUS', 'NEPTUNE'])
    for (const body of portraits) {
      expect(body.daylightPhaseDeg).toBe(40)
      expect(body.daylightNorthDeg).toBe(body.id === 'VENUS' ? -21 : undefined)
      expect(SOL_SCENE.viewer.homePoses.has(body.id)).toBe(false)
    }
    expect(getSceneDefinition('trappist-1')!.bodies.some((b) => b.daylightPhaseDeg != null)).toBe(false)
  })

  it('requires a valid projected pole and a daylight phase for tilted views', () => {
    for (const change of [{ bodyFixedFrame: undefined }, { daylightPhaseDeg: undefined }, { daylightNorthDeg: 90 }]) {
      expect(() =>
        validateSceneDefinition({
          ...SOL_SCENE,
          bodies: SOL_SCENE.bodies.map((b) => (b.id === 'VENUS' ? { ...b, ...change } : b)),
        }),
      ).toThrow('Invalid daylight north')
    }
  })

  it('requires a fixed frame for oblate figures even with a daylight portrait', () => {
    expect(() =>
      validateSceneDefinition({
        ...SOL_SCENE,
        bodies: SOL_SCENE.bodies.map((b) => (b.id === 'JUPITER' ? { ...b, bodyFixedFrame: undefined } : b)),
      }),
    ).toThrow('Invalid oblate figure')
  })

  it('rejects competing focus directions and invalid daylight phases', () => {
    for (const change of [{ focusLongitudeRad: 0 }, { daylightPhaseDeg: 0 }, { daylightPhaseDeg: 120 }]) {
      expect(() =>
        validateSceneDefinition({
          ...SOL_SCENE,
          bodies: SOL_SCENE.bodies.map((b) => (b.id === 'JUPITER' ? { ...b, ...change } : b)),
        }),
      ).toThrow('Invalid daylight focus')
    }
  })

  it('requires a body-fixed frame to focus a chosen longitude', () => {
    const scene = getSceneDefinition('trappist-1')!
    const b = scene.bodies.find((body) => body.id === 'b')!
    expect(() =>
      validateSceneDefinition({
        ...scene,
        bodies: scene.bodies.map((body) => (body === b ? { ...b, bodyFixedFrame: undefined } : body)),
      }),
    ).toThrow('Invalid body-fixed focus longitude')
  })

  it('links each TRAPPIST-1 planet to its own measurements and separates them from model notes', () => {
    const timings = readFileSync('custom-kernels/trappist-1/research/raw/agol-2021/T1_timings_20191203.txt', 'utf8')
      .trim()
      .split('\n')
    const { bodies } = getSceneDefinition('trappist-1')!
    for (const body of bodies) {
      const research = body.research!
      expect(research.observationSources.length).toBeGreaterThan(0)
      expect(research.modelSources.some(({ url }) => url.endsWith('/trappist-1/README.md'))).toBe(true)
      expect(research.interpretation).toBeTruthy()

      // The authors number the planets from 1 (b) through 7 (h).
      const planet = 'bcdefgh'.indexOf(body.id) + 1
      for (const { url } of research.observationSources) {
        if (!planet || !url.includes('T1_timings_20191203.txt')) continue
        const lines = timings.flatMap((row, i) => (row.startsWith(`${planet},`) ? [i + 1] : []))
        expect(new URL(url).hash).toBe(`#L${lines[0]}-L${lines.at(-1)}`)
        expect(timings.slice(lines[0] - 1, lines.at(-1))).toHaveLength(lines.length)
      }
    }
  })

  it('rejects duplicate body IDs and dangling references', () => {
    expect(() => validateSceneDefinition({ ...SOL_SCENE, bodies: [...SOL_SCENE.bodies, SOL_SCENE.bodies[0]] })).toThrow(
      'duplicate body ID',
    )
    expect(() =>
      validateSceneDefinition({ ...SOL_SCENE, viewer: { ...SOL_SCENE.viewer, initialFocusId: 'MISSING' } }),
    ).toThrow('Initial focus')
    expect(() =>
      validateSceneDefinition({ ...SOL_SCENE, primaryLight: { ...SOL_SCENE.primaryLight, bodyId: 'EARTH' } }),
    ).toThrow('must name a star')
  })

  it('rejects invalid timing, orbit sampling, and duplicate kernel paths', () => {
    expect(() => validateSceneDefinition({ ...SOL_SCENE, time: { ...SOL_SCENE.time, quantumSec: 0 } })).toThrow(
      'Invalid time bounds or step settings',
    )
    const sampledBody: SceneDefinition['bodies'][number] = {
      ...SOL_SCENE.bodies[0],
      orbitGuide: { center: 'SUN', spanSec: 30, resampleEverySec: Infinity },
    }
    expect(() =>
      validateSceneDefinition({ ...SOL_SCENE, bodies: [sampledBody, ...SOL_SCENE.bodies.slice(1)] }),
    ).toThrow('Invalid orbit guide sampling')
    const kernels = SOL_SCENE.kernelPack.kernels
    expect(() => validateSceneDefinition({ ...SOL_SCENE, kernelPack: { kernels: [...kernels, kernels[0]] } })).toThrow(
      'duplicate kernel path',
    )
  })
})
