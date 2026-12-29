import { assert, expect, it } from 'vitest'

import { resolveSceneRoute } from './sceneRoute.js'

it('links the Sol inspector to the observations and models behind the fixed northern portrait', () => {
  const route = resolveSceneRoute('/sol', '/')
  assert(route.kind === 'scene')
  const research = route.scene.bodies.find((body) => body.id === 'URANUS')?.research
  assert(research)
  expect(research.artworkLabel).toBe('Uranus · November 2022 weather')
  expect(research.observations).toContain('November 10, 2022')
  expect(research.observations).toContain('north pole')
  expect(research.observationSources.map(({ url }) => url)).toContain('https://doi.org/10.17909/T9G593')
  expect(research.assumptions).toContain('at every date')
  expect(research.modelSources.map(({ url }) => url)).toContain('https://doi.org/10.1093/mnras/stad3761')
  expect(research.interpretation).toContain('south of 30° S')
})
