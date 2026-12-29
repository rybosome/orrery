import type { GiantAppearance } from '../scene/GiantClouds.js'
import type { BodyResearch } from './sceneDefinition.js'

const root = 'static/textures/planets/neptune-1989/'
const pair = (level: string) => ({
  color: root + level + '/color.png',
  optics: root + level + '/optics.png',
})

/** V89b, fixed to IAU_NEPTUNE with the Great Dark Spot at 90° E, 22° S. */
export const neptuneClouds: GiantAppearance = {
  profile: 'neptune',
  colorScale: 0.68,
  maps: { preview: pair('preview'), medium: pair('medium'), full: pair('full') },
}

export const neptuneResearch: BodyResearch = {
  artworkLabel: 'Neptune · 14 August 1989 weather',
  observations:
    'Voyager 2 images from August 14, 1989 guide the shapes of the Great Dark Spot, its bright southern streamer and a smaller oval on the far side. Credit NASA/JPL-Caltech and the PDS Ring-Moon Systems Node.',
  observationSources: [
    { label: 'Voyager 2 ISS · calibrated images', url: 'https://pds-rings.seti.org/voyager/iss/calib_images.html' },
  ],
  assumptions:
    'The same weather rotates with Neptune at every date. SPICE sets the pole, rotation and sunlight. The Great Dark Spot sits at an estimated 90° E, 22° S. This view omits the faint rings and arcs.',
  modelSources: [
    { label: 'Irwin et al. · visible colors', url: 'https://doi.org/10.1093/mnras/stad3761' },
    { label: 'Payne et al. · albedo spectra', url: 'https://doi.org/10.3847/PSJ/ae2feb' },
  ],
  interpretation:
    'The illustration emphasizes cloud contrast against the blue-green disk. The spacing of the two storms, fine strands, cloud heights and weather near the poles are artistic choices.',
}
