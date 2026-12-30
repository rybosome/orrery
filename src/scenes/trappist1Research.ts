import type { BodyResearch } from './sceneDefinition.js'

const orbits = { label: 'Agol et al. (2021)', url: 'https://doi.org/10.3847/PSJ/abd022' }
const notes = {
  label: 'Our research notes',
  url: 'https://github.com/rybosome/orrery/blob/main/custom-kernels/trappist-1/README.md',
}
const rotation = { label: 'Turbet et al. (2018)', url: 'https://doi.org/10.1051/0004-6361/201731620' }
const heat = { label: 'Gillon et al. (2026)', url: 'https://doi.org/10.1038/s41550-026-02806-9' }
const timings = {
  label: 'Transit times',
  url: 'https://github.com/ericagol/TRAPPIST1_Spitzer/blob/0a417ab77425a016eed2b492efa8a556631ac152/data/T1_timings_20191203.txt',
}

/** Reading notes for the surfaces, light and motions in this scene. */
export const trappistResearch = {
  star: {
    artworkLabel: 'Illustrative lighting',
    observations:
      'Seen from Earth, TRAPPIST-1 dims each time one of its seven planets passes in front of it. The study we use includes 447 measurements of when this happened.',
    observationSources: [timings],
    assumptions:
      'The planets pull on the star as they orbit it. We calculate how all eight bodies move around their shared center of mass. We keep the light steady throughout playback.',
    modelSources: [orbits, notes],
    interpretation:
      'We chose a warm light for the planets and added a glow around the star. We placed the band of the Milky Way behind planet b and filled the sky with stars at invented positions.',
  },
  b: {
    artworkLabel: 'Imagined surface',
    observations:
      'The Webb telescope measured infrared light from the day side of planet b. It found no clear signal from the night side. These measurements cannot show individual craters.',
    observationSources: [
      heat,
      {
        label: 'Webb eclipse graph',
        url: 'https://science.nasa.gov/asset/webb/rocky-exoplanet-trappist-1-b-secondary-eclipse-light-curve/',
      },
    ],
    assumptions:
      'We calculate the orbit from the times planet b crosses in front of its star. The contrast between day and night makes a thick atmosphere unlikely, so we show bare rock without haze.',
    modelSources: [orbits, notes],
    interpretation:
      'In our version of planet b, lava buried old craters and cooled into the dark plains. A broken arc of copper-colored crust still shows through. We call it the Drowned Ring.',
  },
  c: {
    artworkLabel: 'Imagined surface',
    observations:
      'As planet c moved behind its star, Webb recorded a drop in infrared light. The missing light tells us how much heat came from the planet’s day side.',
    observationSources: [
      heat,
      {
        label: 'Webb measurements',
        url: 'https://science.nasa.gov/asset/webb/trappist-1-c-emission-spectra/',
      },
    ],
    assumptions:
      'We use the timing of planet c’s crossings in front of the star to trace its orbit. The heat measurements leave room for a thin atmosphere. We chose to show exposed rock with no visible haze.',
    modelSources: [orbits, notes],
    interpretation:
      'We call this landscape The Crossing. In our imagined history, impacts spread pale crushed rock across the lowlands. As the crust cooled, it buckled into a ridge that cuts across an older crater. Webb cannot see these features or their colors.',
  },
  d: {
    artworkLabel: 'Imagined surface',
    observations:
      'Webb measured how much light planet d blocked during two crossings of its star. After accounting for bright patches on the star, astronomers found no clear signs of gases around the planet.',
    observationSources: [
      { label: 'Piaulet-Ghorayeb et al. (2025)', url: 'https://doi.org/10.3847/1538-4357/adf207' },
      {
        label: 'Webb observations',
        url: 'https://science.nasa.gov/missions/webb/webb-narrows-atmospheric-possibilities-for-earth-sized-exoplanet-trappist-1-d/',
      },
    ],
    assumptions:
      'We use the timing of crossings to trace planet d’s orbit. A thin atmosphere could escape detection. High clouds could also hide gases below them. We chose to show an airless world.',
    modelSources: [orbits, notes],
    interpretation:
      'We call the bend in the dark plain The Cleft. In our imagined history, lava cooled around a wedge of older rock. Farther north, an impact scattered bronze-colored fragments beside a crater. Webb cannot see these details.',
  },
  e: {
    artworkLabel: 'Imagined surface',
    observations:
      'Our orbit study includes 49 crossings of planet e in front of its star. In four later crossings, Webb measured how much light e blocked at different wavelengths. Patches on the star make it hard to tell whether e has an atmosphere.',
    observationSources: [
      { ...timings, url: `${timings.url}#L322-L370` },
      { label: 'Espinoza et al. (2025)', url: 'https://doi.org/10.3847/2041-8213/adf42e' },
      { label: 'Glidden et al. (2025)', url: 'https://doi.org/10.3847/2041-8213/adf62e' },
    ],
    assumptions:
      'We use the crossing times to trace the orbit. We assume roughly the same side faces the star throughout the year. We imagine e kept enough air and water for part of an ocean to stay open on that side.',
    modelSources: [orbits, { label: 'Sergeev et al. (2022)', url: 'https://doi.org/10.3847/PSJ/ac6cf2' }, notes],
    interpretation:
      'We call the chain of volcanic islands The Breakwater. In our imagined history, the islands hold back a shelf of ice. Follow its long point toward a wisp of cloud. Two more islands rise out of the dark water beyond it.',
  },
  f: {
    artworkLabel: 'Imagined surface',
    observations:
      'Our orbit study includes 33 crossings of planet f in front of its star. During five later crossings, Webb recorded light at different wavelengths. The star flared during each visit. These observations cannot tell us whether the surface is frozen.',
    observationSources: [
      { ...timings, url: `${timings.url}#L371-L403` },
      { label: 'Lim et al. (2026)', url: 'https://doi.org/10.3847/1538-3881/ae990a' },
    ],
    assumptions:
      'We use the crossing times to trace the orbit. We assume roughly the same side faces the star throughout the year. We imagine an ocean cold enough for a sheet of ice to cover it.',
    modelSources: [orbits, rotation, notes],
    interpretation:
      'We call the sharp step in the dark ice The Offset. In our imagined history, two plates slipped past each other. Broken white ice piled up on one side and the gap froze over. A few rocky islands rise through the ice on the other side.',
  },
  g: {
    artworkLabel: 'Imagined surface',
    observations:
      'Our orbit study includes 30 crossings of planet g in front of its star. The planet receives about a quarter as much starlight per square meter as Earth does. These measurements cannot tell us whether ice covers the surface.',
    observationSources: [{ ...timings, url: `${timings.url}#L404-L433` }, orbits],
    assumptions:
      'We use the crossing times to trace the orbit. We assume roughly the same side faces the star throughout the year. We imagine a cold world where ice fills the valleys and only the highest ridges stand clear.',
    modelSources: [orbits, rotation, notes],
    interpretation:
      'We call this branching mountain divide The Comb. Follow two glaciers around the hooked spur. They meet and spread into a fan beside the last peaks of a ridge buried in ice.',
  },
  h: {
    artworkLabel: 'Imagined surface',
    observations:
      'Our orbit study includes 14 crossings of planet h in front of its star. Webb watched two later crossings. Patches on the star affected the first measurement. The second showed no clear signs of an atmosphere.',
    observationSources: [
      { ...timings, url: `${timings.url}#L434-L447` },
      { label: 'Peacock et al. (2026)', url: 'https://doi.org/10.3847/1538-3881/aeb943' },
    ],
    assumptions:
      'We use the crossing times to trace the orbit. We assume roughly the same side faces the star throughout the year. We chose a clear sky, though the measurements also allow a hazy atmosphere of nitrogen and methane.',
    modelSources: [orbits, rotation, notes],
    interpretation:
      'We call this broken circle The Missing Rim. In our imagined history, a younger impact cut away the eastern wall. Look across the dark plain to the west. The pale flecks are frost in deep hollows.',
  },
} satisfies Record<string, BodyResearch>
