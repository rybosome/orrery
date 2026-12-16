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

  it('keeps physical body IDs, SPICE targets, and frames distinct', () => {
    expect(SOL_SCENE.bodies.find((body) => body.id === 'JUPITER')).toMatchObject({
      body: 5,
      naifIds: { body: 599 },
      bodyFixedFrame: 'IAU_JUPITER',
      style: { label: 'Jupiter' },
    })
  })

  it('places the Drowned Ring under the focus camera on b alone', () => {
    const scene = getSceneDefinition('trappist-1')!
    const detailed = scene.bodies.filter((body) => body.style.appearance.surface.highDetail)
    expect(detailed.map((body) => body.id)).toEqual(['b'])
    const b = detailed[0]
    expect(b.focusLongitudeRad).toBeCloseTo((-53 * Math.PI) / 180)
    expect(b.style.appearance.textureLongitudeOffsetRad! - Math.PI / 2).toBeCloseTo(b.focusLongitudeRad!)
    expect(b.style.appearance.surface.texture?.color).toBe('#ffffff')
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
        expect(research.observations).toContain(String(lines.length))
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
    ).toThrow('only star')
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
