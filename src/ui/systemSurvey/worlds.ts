import keplerLimits from '../../../custom-kernels/kepler-47/research/results/limits.csv?raw'
import keplerTimes from '../../../custom-kernels/kepler-47/research/results/transits.csv?raw'
import trappistTimes from '../../../custom-kernels/trappist-1/research/raw/agol-2021/T1_timings_20191203.txt?raw'
import { KEPLER47_SCENE } from '../../scenes/kepler47.js'
import type { BodyResearch, ResearchSource } from '../../scenes/sceneDefinition.js'
import { TRAPPIST1_SCENE } from '../../scenes/trappist1.js'
import { trappistOrbitSources, trappistResearch } from '../../scenes/trappist1Research.js'

export type World = {
  id: string
  letter: string
  title: string
  summary: string
  radiusKm: number
  periodDays: number
  /** Measured transit times on the same 0–1 scale for every planet in this system. */
  timings: readonly number[]
  research: BodyResearch
}

type Note = {
  text: string
  sources: readonly ResearchSource[]
}

export type SurveySystem = {
  name: string
  observed: string
  modeled: string
  observationsTitle: string
  modelTitle: string
  overview: {
    observations: Note
    reconstruction: Note
    interpretation: Note
    check: Note & {
      /** Counts within each window, in orbital order. Verified against the model in timings.test.ts. */
      windows: readonly { seconds: number; counts: readonly number[] }[]
    }
  }
  worlds: readonly World[]
  star?: BodyResearch
  timingStart: string
  timingEnd: string
}

// Both tables put the planet and measured midtime in columns 1 and 3.
// Kepler's nine blank midtimes have model predictions only. Keep those gaps.
function timeline(rows: string[]) {
  const measurements = rows
    .map((row) => row.split(','))
    .filter(([, , time]) => time !== '')
    .map(([planet, , time]) => ({ planet, day: Number(time) }))
    .sort((a, b) => a.day - b.day)
  const start = measurements[0].day
  const span = measurements[measurements.length - 1].day - start
  return (id: string) => measurements.filter(({ planet }) => planet === id).map(({ day }) => (day - start) / span)
}

const trappistTransits = timeline(trappistTimes.trim().split(/\r?\n/))
const keplerTransits = timeline(keplerTimes.trim().split(/\r?\n/).slice(1))

// The open guides in the binary scene cover a drawing interval. Use the
// fitted periods from Orosz et al., Table 5, for the length of each year.
const keplerPeriods = new Map(
  keplerLimits
    .trim()
    .split(/\r?\n/)
    .map((row) => row.split(','))
    .filter(([, parameter]) => parameter === 'period_d')
    .map(([planet, , days]) => [planet, Number(days)]),
)

const trappistArt = {
  b: {
    title: 'The Drowned Ring',
    summary: 'A copper-colored arc marks the rim of a crater buried in lava.',
  },
  c: {
    title: 'The Crossing',
    summary: 'A ridge of buckled rock cuts across an ancient crater on the pale plains.',
  },
  d: {
    title: 'The Cleft',
    summary: 'A river of lava cooled around a wedge of much older rock.',
  },
  e: {
    title: 'The Breakwater',
    summary: 'Volcanic islands hold back a shelf of ice at the edge of an open ocean.',
  },
  f: {
    title: 'The Offset',
    summary: 'A dark seam traces where two plates of ice slipped past each other.',
  },
  g: {
    title: 'The Comb',
    summary: 'Glaciers have filled the valleys. Only the highest ridges rise above the ice.',
  },
  h: {
    title: 'The Missing Rim',
    summary: 'An impact tore away a crater’s eastern wall. Frost dots the hollows beyond.',
  },
}

const orosz = { label: 'Orosz et al. (2019)', url: 'https://doi.org/10.3847/1538-3881/ab0ca0' }
export const project = 'https://github.com/rybosome/orrery/blob/main'
const keplerRoot = `${project}/custom-kernels/kepler-47`
const trappistRoot = `${project}/custom-kernels/trappist-1`
function orbitSources(root: string): ResearchSource[] {
  return [
    { label: 'Orbit calculations', url: `${root}/research/analysis/orbital-solution.md` },
    { label: 'Timing checks', url: `${root}/validation/README.md` },
    { label: 'Playback files (SPICE)', url: `${root}/release.md` },
  ]
}
const crossings = { label: 'Transit times', url: `${keplerRoot}/research/results/transits.csv` }
const notes = { label: 'Our research notes', url: `${keplerRoot}/README.md` }

const keplerArt = {
  b: {
    title: 'The Window',
    summary: 'A long break in the ivory haze reveals blue-green clouds far below.',
    research: {
      artworkLabel: 'Imagined clouds',
      observations:
        'The dips in starlight put b’s diameter at just over three times Earth’s. Its mass is harder to measure. Estimates range from a few Earth masses to more than twenty.',
      observationSources: [orosz, { ...crossings, url: `${crossings.url}#L2-L32` }],
      assumptions:
        'When the scene opens, the two suns are nearly 7° apart in b’s sky. Only the brighter sun casts shadows in Orrery. We borrowed b’s 16-hour spin from Neptune.',
      modelSources: [
        notes,
        { label: 'Light and spin', url: `${project}/docs/planet-art/kepler-47b/README.md#orientation-and-light` },
        { label: 'Banik (2025)', url: 'https://arxiv.org/abs/2501.09644' },
      ],
      interpretation:
        'Look for thin strands crossing the gap in the ivory haze. Where they bunch together, they cast shadows on the blue-green clouds below. We put the two cloud layers 50 km apart.',
    },
  },
  d: {
    title: 'The Bend',
    summary: 'Bands of slate-blue cloud sweep south around a cluster of bright cloud tops.',
    research: {
      artworkLabel: 'Imagined clouds',
      observations:
        'Kepler-47’s largest planet was the last one discovered. An unexplained dip in starlight led astronomers to d, a world seven times as wide as Earth orbiting between b and c.',
      observationSources: [orosz, { ...crossings, url: `${crossings.url}#L33-L40` }],
      assumptions:
        'Our model includes two passes that Kepler couldn’t time. In all eight, d clips the edge of the brighter star. On the first four, d blocks some light even though its center stays outside the star’s disk.',
      modelSources: [notes, { label: 'Grazing transits', url: `${keplerRoot}/validation/README.md#model-events` }],
      interpretation:
        'We gave d a 20-hour spin. Follow the blue cloud bands as they turn south. On the inside of the bend, the bands break into smaller clouds whose pale tops cast shadows into the haze.',
    },
  },
  c: {
    title: 'The Broken Collar',
    summary: 'Two shelves of white cloud curl past each other above a deep indigo gap.',
    research: {
      artworkLabel: 'Imagined clouds',
      observations:
        'With a diameter 4.65 times Earth’s, c has about 100 times Earth’s volume. Yet astronomers estimate that it has only two to five times Earth’s mass.',
      observationSources: [orosz, { ...crossings, url: `${crossings.url}#L41-L44` }],
      assumptions:
        'Such a low density suggests a deep layer of hydrogen and helium. One model favors haze, but the answer depends on c’s mass. Within the range astronomers measured, clear skies are possible too.',
      modelSources: [notes, { label: 'Tang et al. (2025)', url: 'https://arxiv.org/abs/2510.02201' }],
      interpretation:
        'We gave c an 18-hour spin. Two white cloud banks almost meet in the north. Follow the indigo channel between them to see small curls unravel along its edge.',
    },
  },
}

/** Compare measured transits, fitted orbits and imagined landscapes in orbital order. */
export const systems: Record<'trappist-1' | 'kepler-47', SurveySystem> = {
  'trappist-1': {
    name: TRAPPIST1_SCENE.title,
    observationsTitle: 'Seven planets dim one star',
    observed:
      'Astronomers timed 447 dips in starlight as planets crossed in front of TRAPPIST-1. Each crossing is a transit. The depth of the dip helps us estimate the planet’s size. How often it returns tells us the length of its year.',
    modelTitle: 'Why planets arrive early or late',
    modeled:
      'A fixed timetable for planet f can be off by an hour. In our model the planets tug on one another, shifting the time of each crossing. Astronomers used those shifts to estimate each planet’s mass.',
    overview: {
      observations: {
        text: 'TRAPPIST-1 dims as its seven rocky planets cross in front of it. Astronomers timed 447 of these transits. Each planet’s gravity shifts the others’ arrival times. Agol and colleagues used those shifts to estimate the planets’ masses.',
        sources: trappistOrbitSources,
      },
      reconstruction: {
        text: 'Starting with the masses, positions and speeds from that study, we calculated how gravity moves all eight bodies. We checked when the planets would cross the star as seen from Earth. Orrery replays those orbits between 2015 and 2019.',
        sources: orbitSources(trappistRoot),
      },
      interpretation: {
        text: 'We assume each planet turns once per orbit, so the star hangs almost still in its sky. Starlight is about 29 times as intense at the innermost planet as at the outermost. We imagined how that contrast might shape seven landscapes, from lava plains to ice fields.',
        sources: [
          { label: 'Rotation and climate', url: 'https://doi.org/10.1051/0004-6361/201731620' },
          { label: 'Orbits and starlight', url: 'https://doi.org/10.3847/PSJ/abd022' },
          { label: 'Seven surfaces', url: `${project}/docs/planet-art/trappist-1.md#one-star-seven-surfaces` },
        ],
      },
      check: {
        windows: [
          { seconds: 30, counts: [99, 69, 28, 21, 17, 14, 4] },
          { seconds: 60, counts: [130, 87, 36, 29, 25, 22, 8] },
          { seconds: 120, counts: [153, 100, 42, 40, 28, 26, 11] },
          { seconds: 300, counts: [161, 107, 49, 47, 33, 29, 11] },
        ],
        text: 'The typical gap was 25 seconds for the observations used to fit the orbits. Years later, Webb saw h cross twice, each time about half an hour later than predicted.',
        sources: [
          { label: 'Timing data', url: `${trappistRoot}/validation/timing-summary.csv` },
          { label: 'Later Webb transits', url: 'https://doi.org/10.3847/2515-5172/ad8b46' },
        ],
      },
    },
    timingStart: '17 Sep 2015',
    timingEnd: '28 Oct 2019',
    star: trappistResearch.star,
    worlds: Object.entries(trappistArt).map(([letter, art]) => {
      const body = TRAPPIST1_SCENE.bodies.find(({ id }) => id === letter)!
      // Agol et al. number the planets from 1 (b) through 7 (h).
      const planet = 'bcdefgh'.indexOf(letter) + 1
      return {
        ...art,
        id: body.id,
        letter,
        radiusKm: body.style.radiusKm,
        periodDays: body.orbitGuide!.periodSec! / 86_400,
        timings: trappistTransits(String(planet)),
        research: body.research!,
      }
    }),
  },
  'kepler-47': {
    name: KEPLER47_SCENE.title,
    observationsTitle: 'Three planets cross a moving star',
    observed:
      'Kepler saw deep dips in light when the two stars eclipsed each other. Smaller dips revealed 34 crossings of the brighter star by three planets. One crossing by b lasted about three hours and the next nearly eleven.',
    modelTitle: 'Why a crossing can last three hours or eleven',
    modeled:
      'When the star and planet move in opposite directions across the sky, the crossing is quick. When they move together, it can stretch on for hours. The crossing times, eclipses and the star’s speed help pin down all five orbits.',
    overview: {
      observations: {
        text: 'Three planets orbit a pair of stars. The Kepler telescope saw the stars eclipse each other every seven and a half days. Smaller dips in light revealed planets passing in front of the brighter star. Astronomers timed 34 of these transits.',
        sources: [orosz, crossings, { label: 'Eclipse times', url: `${keplerRoot}/research/results/eclipses.csv` }],
      },
      reconstruction: {
        text: 'Orosz and colleagues combined those changes in light with measurements of the brighter star’s speed. We used their starting positions, speeds and masses to calculate how all five bodies move under gravity. Orrery plays back those paths from 2009 to 2013.',
        sources: [
          { label: 'Stellar velocities', url: `${keplerRoot}/research/results/rv.csv` },
          ...orbitSources(keplerRoot),
        ],
      },
      interpretation: {
        text: 'All three planets are larger than Earth. The outer two are so light for their size that astronomers suspect deep layers of hydrogen and helium. The innermost planet’s mass is still uncertain. The cloud patterns and length of day on each world are our interpretation.',
        sources: [
          { label: 'Sizes and masses', url: 'https://arxiv.org/pdf/1904.07255#page=52' },
          { label: 'Rotation models', url: 'https://arxiv.org/abs/2105.02336' },
          { label: 'Three skies', url: `${project}/docs/planet-art/kepler-47.md#what-we-assume` },
        ],
      },
      check: {
        windows: [
          { seconds: 300, counts: [3, 4, 3] },
          { seconds: 600, counts: [10, 4, 4] },
          { seconds: 1800, counts: [20, 5, 4] },
          { seconds: 3600, counts: [22, 6, 4] },
        ],
        text: 'Kepler timed 34 of the 43 crossings in the study. A typical crossing lasted nearly five hours, with a nine-minute gap between the measured midpoint and our calculation.',
        sources: [
          { label: 'Timing data', url: `${keplerRoot}/validation/transit-check.csv` },
          { label: 'Our research notes', url: notes.url },
        ],
      },
    },
    timingStart: '17 May 2009',
    timingEnd: '26 Apr 2013',
    worlds: Object.entries(keplerArt).map(([letter, art]) => {
      const body = KEPLER47_SCENE.bodies.find(({ id }) => id === `planet-${letter}`)!
      return {
        ...art,
        id: body.id,
        letter,
        radiusKm: body.style.radiusKm,
        periodDays: keplerPeriods.get(letter)!,
        timings: keplerTransits(letter),
      }
    }),
  },
}
