import type { BodyResearch } from './sceneDefinition.js'

const orbits = { label: 'Agol et al. (2021)', url: 'https://doi.org/10.3847/PSJ/abd022' }
const notes = {
  label: 'Our research notes',
  url: 'https://github.com/rybosome/orrery/blob/main/custom-kernels/trappist-1/README.md',
}
const heat = { label: 'Gillon et al. (2026)', url: 'https://doi.org/10.1038/s41550-026-02806-9' }
const peacock = { label: 'Peacock et al. (2026)', url: 'https://doi.org/10.3847/1538-3881/aeb943' }
const timings = {
  label: 'Transit times',
  url: 'https://github.com/ericagol/TRAPPIST1_Spitzer/blob/0a417ab77425a016eed2b492efa8a556631ac152/data/T1_timings_20191203.txt',
}

export const trappistOrbitSources = [orbits, notes, timings]

/** Reading notes for the surfaces, light and motions in this scene. */
export const trappistResearch = {
  star: {
    artworkLabel: 'Illustrative lighting',
    observations:
      'Webb caught the innermost planet, b, and the outermost, h, crossing TRAPPIST-1 together. The star also flared during that visit.',
    observationSources: [peacock],
    assumptions:
      'All seven planets tug on the star. When the scene opens, the system’s center of mass lies just 205 km from the star’s center, well inside its 83,000 km radius.',
    modelSources: [
      orbits,
      {
        label: 'Opening positions',
        url: 'https://github.com/rybosome/orrery/blob/main/custom-kernels/trappist-1/validation/epoch-checkpoints.csv#L18',
      },
      notes,
    ],
    interpretation:
      'We gave the star a steady glow and left out the flares. In the opening view, the Milky Way runs behind the dark edge of planet b. We chose that angle and the positions of the background stars.',
  },
  b: {
    artworkLabel: 'Imagined surface',
    observations:
      'Webb’s infrared measurements put b’s dayside temperature near 230 °C. As the night side turned toward Earth, the glow faded below what Webb could reliably detect.',
    observationSources: [
      heat,
      {
        label: 'Webb eclipse graph',
        url: 'https://science.nasa.gov/asset/webb/rocky-exoplanet-trappist-1-b-secondary-eclipse-light-curve/',
      },
      {
        label: 'Dayside temperature',
        url: 'https://science.nasa.gov/asset/webb/rocky-exoplanet-trappist-1-b-dayside-temperature-comparison/',
      },
    ],
    assumptions:
      'Winds in a thick atmosphere could carry heat to the night side. The sharp contrast fits the world we show here, where dark rock absorbs starlight and radiates the heat back into space.',
    modelSources: [notes],
    interpretation:
      'Lava flooded a crater and buried all but a copper-colored arc of its rim. Follow the dark plains through the gap in the Drowned Ring. Smaller craters mark impacts that came after the lava cooled.',
  },
  c: {
    artworkLabel: 'Imagined surface',
    observations:
      'Webb measured c’s infrared glow at a wavelength that carbon dioxide absorbs. The day side was brighter than astronomers would expect through a thick atmosphere like Venus’s.',
    observationSources: [
      { label: 'Zieba et al. (2023)', url: 'https://doi.org/10.1038/s41586-023-06232-z' },
      {
        label: 'Webb measurements',
        url: 'https://science.nasa.gov/asset/webb/trappist-1-c-emission-spectra/',
      },
    ],
    assumptions:
      'Bare rock and a thin, cloudless layer of carbon dioxide both fit the measurement. We chose exposed rock with no haze over the pale plains.',
    modelSources: [heat, notes],
    interpretation:
      'At The Crossing, trace the faint curve of an old crater wall until it disappears beneath a ridge. A smaller crater cuts into the ridge itself. We imagined the crust buckling between those two impacts.',
  },
  d: {
    artworkLabel: 'Imagined surface',
    observations:
      'Webb watched d cross its star twice. After accounting for bright patches on the star, astronomers found no clear trace of water vapor, methane or carbon dioxide around d.',
    observationSources: [
      { label: 'Piaulet-Ghorayeb et al. (2025)', url: 'https://doi.org/10.3847/1538-4357/adf207' },
      {
        label: 'Webb observations',
        url: 'https://science.nasa.gov/missions/webb/webb-narrows-atmospheric-possibilities-for-earth-sized-exoplanet-trappist-1-d/',
      },
    ],
    assumptions:
      'High clouds could hide the gases below them. A very thin atmosphere could also escape detection. We show d as an airless world.',
    modelSources: [notes],
    interpretation:
      'Follow the dark plain south through The Cleft to a wedge of pale rock. Lava flowed around that high ground and buried most of an old crater. Farther north, a younger impact scattered bronze-colored fragments.',
  },
  e: {
    artworkLabel: 'Imagined surface',
    observations:
      'Across four transits of e, Webb saw a different pattern of dimming at infrared wavelengths each time. Patches on the star can mimic the signal of gases around e.',
    observationSources: [
      { ...timings, url: `${timings.url}#L322-L370` },
      { label: 'Espinoza et al. (2025)', url: 'https://doi.org/10.3847/2041-8213/adf42e' },
      { label: 'Glidden et al. (2025)', url: 'https://doi.org/10.3847/2041-8213/adf62e' },
    ],
    assumptions:
      'Both a nitrogen-rich atmosphere and an airless world fit the data. We chose a climate in which e has enough air and water for an ocean to stay open under the star while ice spreads from the dark side.',
    modelSources: [{ label: 'Sergeev et al. (2022)', url: 'https://doi.org/10.3847/PSJ/ac6cf2' }, notes],
    interpretation:
      'The advancing ice shelf catches on The Breakwater, a chain of volcanic islands. A warm current keeps a narrow passage open behind the long point. Look beyond it for two more islands in the dark water.',
  },
  f: {
    artworkLabel: 'Imagined surface',
    observations:
      'The star flared during all five Webb visits to f. The clearest readings suggest that if f has an atmosphere of mostly hydrogen and helium, its surface pressure is at most about 2% of Earth’s.',
    observationSources: [
      { ...timings, url: `${timings.url}#L371-L403` },
      { label: 'Lim et al. (2026)', url: 'https://doi.org/10.3847/1538-3881/ae990a' },
    ],
    assumptions:
      'Heavier gases could still form a thicker atmosphere. We imagined an ocean that freezes over even under the midday star. The islands mark a shallow shelf where peaks rise through the ice.',
    modelSources: [notes],
    interpretation:
      'The Offset marks where two plates of ice slid past each other. Look for ridges that stop at the dark seam and resume farther south on the opposite bank. The seam formed as cracks opened and froze shut.',
  },
  g: {
    artworkLabel: 'Imagined surface',
    observations:
      'Astronomers estimate that g is about 13% wider than Earth and 32% more massive. At its distance from the star, it receives about a quarter as much starlight per square meter as Earth does.',
    observationSources: [{ ...timings, url: `${timings.url}#L404-L433` }, orbits],
    assumptions:
      'A dry planet and one with a larger iron core and nearly 4% water by mass can both match g’s size. We chose enough water to bury the valleys in ice while leaving the highest ridges exposed.',
    modelSources: [{ label: 'Interior models', url: 'https://doi.org/10.1051/0004-6361/202450307' }, notes],
    interpretation:
      'Two glaciers curl around a hooked spur of The Comb and spread into a fan where they meet. Follow the dark ridge into the fan. Its peaks disappear one by one beneath the ice.',
  },
  h: {
    artworkLabel: 'Imagined surface',
    observations:
      'Webb watched h cross its star twice, 150 days apart. Cool patches on the star likely affected the first measurement. During the second transit, h blocked nearly the same fraction of light at every wavelength Webb measured.',
    observationSources: [{ ...timings, url: `${timings.url}#L434-L447` }, peacock],
    assumptions:
      'An airless planet and a hazy world with nitrogen and methane both fit the data. We chose a clear sky. Over the western hollows, the star stays so low that a nearby crater wall can block it all year.',
    modelSources: [
      notes,
      {
        label: 'Shadow calculations',
        url: 'https://github.com/rybosome/orrery/blob/main/tools/planet-art/trappist-1h/shadows.py',
      },
    ],
    interpretation:
      'A second impact knocked out the eastern wall of an older crater. Look west of The Missing Rim for pale flecks. We imagined frost collecting where the floors of small hollows stay in shadow.',
  },
} satisfies Record<string, BodyResearch>
