import { expect, it } from 'vitest'
import { getSceneDefinition } from '../../scenes/sceneCatalog.js'
import { keplerSequence, october2017, systems } from './worlds.js'

it.each(['trappist-1', 'kepler-47'] as const)('covers the planets of %s in orbital order', (id) => {
  const { worlds, overview } = systems[id]
  const planets = getSceneDefinition(id)!.bodies.filter((body) => body.kind === 'planet')
  expect(worlds.map((world) => world.id)).toEqual(planets.map((body) => body.id))
  expect(worlds.map((world) => world.radiusKm)).toEqual(planets.map((body) => body.style.radiusKm))
  expect(new Set(worlds.map((world) => world.title)).size).toBe(worlds.length)
  expect(overview.observations.sources.some((source) => source.label === 'Transit times')).toBe(true)
  for (const section of Object.values(overview)) {
    expect(section.sources.length).toBeGreaterThanOrEqual(2)
    expect(section.sources.every((source) => source.url.startsWith('https://'))).toBe(true)
  }
  for (const [i, world] of worlds.entries()) {
    expect(world.periodDays).toBeGreaterThan(worlds[i - 1]?.periodDays ?? 0)
    expect(world.research.observationSources.length).toBeGreaterThan(0)
    expect(world.research.modelSources.length).toBeGreaterThan(0)
    expect(world.research.interpretation).toBeTruthy()
    expect(world.timings.every((t, j, times) => t >= 0 && t <= 1 && (j === 0 || t > times[j - 1]))).toBe(true)
  }
})

it('places the 447 TRAPPIST-1 observations on one timeline from the first c transit to the last f transit', () => {
  const { worlds } = systems['trappist-1']
  expect(worlds.map((world) => world.timings.length)).toEqual([161, 107, 53, 49, 33, 30, 14])
  const [b, c, , , f] = worlds
  expect(c.timings[0]).toBe(0)
  expect(f.timings.at(-1)).toBe(1)
  expect(b.timings[0]).toBeCloseTo((7322.51531 - 7282.8057) / (8785.38901 - 7282.8057), 10)
  expect(b.periodDays).toBeCloseTo(1.51088328, 8)
})

it('grounds the starlight comparison in the relative sizes of the nearly circular orbits', () => {
  const { worlds } = systems['trappist-1']
  // Relative orbital radii scale as P^(2/3) and incident flux as 1/r².
  const yearRatio = worlds.at(-1)!.periodDays / worlds[0].periodDays
  expect(Math.round(yearRatio ** (4 / 3))).toBe(29)
})

it('finds all seven planets and the close pair of midpoints in the five-day view', () => {
  const { worlds } = systems['trappist-1']
  const days = worlds.map(({ timings }) =>
    timings
      .filter((t) => t >= october2017.start && t < october2017.end)
      .map((t) => 9 + (5 * (t - october2017.start)) / (october2017.end - october2017.start)),
  )
  expect(days.map((row) => row.length)).toEqual([4, 2, 1, 1, 1, 1, 1])
  const [b, , d] = days
  expect(Math.floor(b[2])).toBe(12)
  expect((d[0] - b[2]) * 1440).toBeCloseTo(9.06, 2)
  expect(worlds[0].modelComparison).toBe('4.6 min')
  expect(worlds[4].modelComparison).toBe('60.5 min')
})

it('keeps measured Kepler durations and their uncertainties distinct from the modeled range', () => {
  const { worlds } = systems['kepler-47']
  expect(keplerSequence.map((event) => event.position)).toEqual(worlds[0].timings.slice(2, 5))
  expect(keplerSequence.map(({ date, hours, error }) => [date, hours, error])).toEqual([
    ['8 Oct 2009', 2.94, 0.69],
    ['25 Nov 2009', 10.83, 2.66],
    ['12 Jan 2010', 3.47, 0.66],
  ])
  expect(worlds.map((world) => world.modelComparison)).toEqual(['3.2–10.4 h', '0.9–4.2 h', '4.3–6.2 h'])
})

it('omits nine Kepler-47 transits without measurements and uses fitted periods', () => {
  const { worlds } = systems['kepler-47']
  expect(worlds.map((world) => world.letter)).toEqual(['b', 'd', 'c'])
  expect(worlds.map((world) => world.timings.length)).toEqual([24, 6, 4])
  expect(worlds.map((world) => world.periodDays)).toEqual([49.4643, 187.366, 303.227])
  const [b, d] = worlds
  expect(b.timings[0]).toBe(0)
  expect(b.timings.at(-1)).toBe(1)
  // Cycle 2 of b and the first two cycles of d have no measured time.
  expect(b.timings[1]).toBeCloseTo((65.24832 + 30.80969) / (1408.9602 + 30.80969), 10)
  expect(d.timings[0]).toBeCloseTo((418.04185 + 30.80969) / (1408.9602 + 30.80969), 10)
})
