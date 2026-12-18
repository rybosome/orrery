import type { BodyResearch } from './sceneDefinition.js'
import type { GiantAppearance } from '../scene/GiantClouds.js'

const root = 'static/textures/planets/jupiter-2019/'
// One optical field remains resident across changes in focused detail.
const optics = root + 'medium/optics.jpg'

/** The v05 color reference uses 20% headroom after the hardware sRGB decode. */
export const jupiterClouds: GiantAppearance = {
  colorScale: 1.2,
  maps: {
    preview: { color: root + 'preview/color.jpg', optics: root + 'preview/optics.jpg' },
    medium: { color: root + 'medium/color.jpg', optics },
    full: { color: root + 'full/color.jpg', optics, wake: root + 'full/wake.jpg' },
  },
}

/** Explain the fixed weather state independently of the live ephemeris. */
export const jupiterResearch: BodyResearch = {
  artworkLabel: 'Jupiter · June 2019 weather',
  observations:
    'The Great Red Spot, its turbulent wake and the belts come from Hubble OPAL maps of June 26, 2019. Credit NASA, ESA, A. A. Simon, M. H. Wong, the OPAL team and STScI/MAST.',
  observationSources: [{ label: 'Hubble OPAL maps', url: 'https://doi.org/10.17909/T9G593' }],
  assumptions:
    'This same weather rotates with System III at every date. The SPICE frame sets orientation and the Jupiter system barycenter sets position. The cloud pattern does not evolve.',
  modelSources: [
    { label: 'Mayorga et al. · Cassini phase curves', url: 'https://arxiv.org/abs/1610.07679' },
    { label: 'Cassini ISS observations', url: 'https://doi.org/10.17189/1520210' },
  ],
  interpretation:
    'Enhanced visible color with a terracotta core and more contrast in the wake. Cloud layers and haze are inferred. Polar circulation, missing areas and fine filaments include reconstruction.',
}
