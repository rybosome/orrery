import keplerLimits from '../../../custom-kernels/kepler-47/research/results/limits.csv?raw'
import keplerTimes from '../../../custom-kernels/kepler-47/research/results/transits.csv?raw'
import keplerModel from '../../../custom-kernels/kepler-47/validation/transit-check.csv?raw'
import trappistTimes from '../../../custom-kernels/trappist-1/research/raw/agol-2021/T1_timings_20191203.txt?raw'
import trappistModel from '../../../custom-kernels/trappist-1/research/results/timing-comparison.csv?raw'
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
  modelComparison: string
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
  observationSources: readonly ResearchSource[]
  modelTitle: string
  modelColumn: string
  modelCaption: string
  modelSources: readonly ResearchSource[]
  imaginedTitle: string
  imagined: string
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
function timeline(rows: string[][]) {
  const measurements = rows
    .filter(([, , time]) => time !== '')
    .map(([planet, , time]) => ({ planet, day: Number(time) }))
    .sort((a, b) => a.day - b.day)
  const start = measurements[0].day
  const span = measurements[measurements.length - 1].day - start
  const position = (day: number) => (day - start) / span
  return {
    position,
    forPlanet: (id: string) => measurements.filter(({ planet }) => planet === id).map(({ day }) => position(day)),
  }
}

function rows(csv: string) {
  return csv
    .trim()
    .split(/\r?\n/)
    .map((row) => row.split(','))
}

const trappistTransits = timeline(rows(trappistTimes))
const keplerRows = rows(keplerTimes).slice(1)
const keplerTransits = timeline(keplerRows)

// The TRAPPIST-1 table dates are BJD − 2450000. Use midnight boundaries
// for the five calendar dates in the inset, in the table's time scale.
export const october2017 = {
  days: [9, 10, 11, 12, 13],
  start: trappistTransits.position(8035.5),
  end: trappistTransits.position(8040.5),
}

// Orosz et al. Table 2, three consecutive transits of b (cycles 4–6).
export const keplerSequence = keplerRows
  .filter(([planet, cycle]) => planet === 'b' && Number(cycle) >= 4 && Number(cycle) <= 6)
  .map(([, , day, , hours, error]) => ({
    position: keplerTransits.position(Number(day)),
    date: new Date((Number(day) + 2455000 - 2440587.5) * 86400000).toLocaleDateString('en-GB', {
      day: 'numeric',
      month: 'short',
      year: 'numeric',
      timeZone: 'UTC',
    }),
    hours: Number(hours),
    error: Number(error),
  }))

// Compare a fixed timetable to the gravitational fit, independently of
// how well either one matches the measured midpoints in Overview.
const shifts = new Map(
  rows(trappistModel)
    .slice(1)
    .map((row) => [row[0], Number(row.at(-1))]),
)
const keplerPasses = rows(keplerModel).slice(1)
function transitRange(letter: string) {
  const hours = keplerPasses.filter((row) => row[0] === letter).map((row) => Number(row[3]))
  return `${Math.min(...hours).toFixed(1)}–${Math.max(...hours).toFixed(1)} h`
}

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
    summary: 'Dark lava plains spill through a copper-colored ring.',
  },
  c: {
    title: 'The Crossing',
    summary: 'Pale, dusty lowlands divide a long ridge in two.',
  },
  d: {
    title: 'The Cleft',
    summary: 'A dark lava channel winds between highlands.',
  },
  e: {
    title: 'The Breakwater',
    summary: 'Islands shelter a narrow channel along the ice shelf.',
  },
  f: {
    title: 'The Offset',
    summary: 'A jagged seam divides two plates of sea ice.',
  },
  g: {
    title: 'The Comb',
    summary: 'Glaciers part around a branching mountain range.',
  },
  h: {
    title: 'The Missing Rim',
    summary: 'Pockets of frost dot the ground beside a broken crater.',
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
    summary: 'A single long opening tapers to a fine point in the ivory haze.',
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
    summary: 'Slate-blue bands turn south around a cluster of bright clouds.',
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
    summary: 'White cloud banks curl past each other high in the north.',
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
    observationsTitle: 'Five days with all seven planets',
    observed:
      'In October 2017, astronomers timed 11 transits in five days. Planet b accounts for four of them, c for two and each of the outer five for one. On 12 October, b and d reached the middle of their crossings just nine minutes apart.',
    observationSources: [
      ...trappistOrbitSources,
      { label: 'Reading the timing data', url: `${trappistRoot}/research/results/README.md#timing-comparisons` },
    ],
    modelTitle: 'How far can a fixed timetable drift?',
    modeled:
      'Planet f crosses the star about once every nine days. Its neighbors speed it up and slow it down. Even the best fixed schedule misses one of f’s crossings by an hour, while b stays within five minutes of schedule.',
    modelColumn: 'Largest shift',
    modelCaption:
      'We fitted a regular timetable to four years of modeled transits for each planet. “Largest shift” is the biggest difference between that timetable and the gravity model.',
    modelSources: [
      { label: 'Fixed timetable comparison', url: `${trappistRoot}/research/results/timing-comparison.csv` },
      {
        label: 'How we fit the timetable',
        url: `${trappistRoot}/research/analysis/orbital-solution.md#trajectory-and-playback`,
      },
      { label: 'Starting positions', url: `${trappistRoot}/research/results/candidate-states.csv` },
    ],
    imaginedTitle: 'Dark shapes against the ice',
    imagined:
      'Compare the dark areas on e, f and g. On e we left part of the ocean open. On f the dark seam has frozen shut. On g the branching lines are mountain ridges rising through the ice.',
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
        modelComparison: shifts.get(letter)!.toFixed(1) + ' min',
        timings: trappistTransits.forPlanet(String(planet)),
        research: body.research!,
      }
    }),
  },
  'kepler-47': {
    name: KEPLER47_SCENE.title,
    observationsTitle: 'Three consecutive transits of planet b',
    observed:
      'These three dips in starlight came about 48 days apart. In October and January, b crossed the brighter star in under four hours. In November the dip lasted almost eleven hours.',
    observationSources: [orosz, crossings, { label: 'Measured durations', url: `${crossings.url}#L5-L7` }],
    modelTitle: 'Why the November transit lasted longer',
    modeled:
      'In October 2009 and January 2010, planet b and star A moved in opposite directions across the sky. In November they moved the same way, so b had to overtake the star. Our model gives 10.4 hours for that transit. Kepler measured 10.8 hours.',
    modelColumn: 'Transit length',
    modelCaption:
      'The range spans the shortest and longest modeled crossings of star A, the brighter star. It includes crossings Kepler missed.',
    modelSources: [
      { label: 'Modeled durations', url: `${keplerRoot}/validation/transit-check.csv` },
      { label: 'How the stars move', url: 'https://arxiv.org/pdf/1904.07255#page=10' },
      { label: 'Starting positions', url: `${keplerRoot}/research/results/states.csv` },
    ],
    imaginedTitle: 'Two layers of cloud',
    imagined:
      'We imagined a darker cloud layer beneath a lighter one on all three planets. Only a sliver of blue-green shows through the haze on b. On d, most of the blue layer is visible. On c, a broad indigo gap separates two banks of white cloud.',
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
        modelComparison: transitRange(letter),
        timings: keplerTransits.forPlanet(letter),
      }
    }),
  },
}
