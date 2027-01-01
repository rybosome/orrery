import { assert, expect, it } from 'vitest'

import { resolveSceneRoute } from './sceneRoute.js'

it('links the Sol inspector to the fixed northern portrait and the changing rings', () => {
  const route = resolveSceneRoute('/sol', '/')
  assert(route.kind === 'scene')
  const research = route.scene.bodies.find((body) => body.id === 'URANUS')?.research
  assert(research)
  expect(research.artworkLabel).toBe('Uranus · November 2022 weather')
  expect(research.observations).toContain('November 10, 2022')
  expect(research.observations).toContain('north pole')
  expect(research.observationSources.map(({ url }) => url)).toEqual(
    expect.arrayContaining([
      'https://doi.org/10.17909/T9G593',
      'https://science.nasa.gov/photojournal/rings-of-uranus-2/',
      'https://pds-rings.seti.org/voyager/pps/profiles.html',
    ]),
  )
  expect(research.assumptions).toContain('at every date')
  expect(research.assumptions).toContain('Epsilon')
  expect(research.modelSources.map(({ url }) => url)).toEqual(
    expect.arrayContaining(['https://doi.org/10.1093/mnras/stad3761', 'https://arxiv.org/abs/2401.04634']),
  )
  expect(research.interpretation).toContain('south of 30° S')
  expect(research.interpretation).toContain('scattered light')
})
