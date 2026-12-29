/** Upper reflecting deck, 70 km above the solid Venus reference figure. */
export const VENUS_CLOUD_RADIUS_KM = 6_121.8

import type { BodyResearch } from './sceneDefinition.js'
import type { GiantMaps } from '../scene/giantMaps.js'

const root = 'static/textures/planets/venus/'
const level = (suffix: string) => ({
  color: root + 'weather' + suffix + '.png',
  optics: root + 'optics' + suffix + '.png',
})

export const venusMaps: GiantMaps = { preview: level('-small'), full: level('') }
export const venusResearch: BodyResearch = {
  artworkLabel: 'Venus · Into evening',
  observations:
    'The ribbon and branching fold follow Akatsuki ultraviolet maps from December 23, 2016. MESSENGER visible images guide the pale color and the soft light along the limb.',
  observationSources: [
    { label: 'Akatsuki UVI · Watanabe et al., ISAS/JAXA DARTS', url: 'https://doi.org/10.17597/isas.darts/vco-00300' },
    { label: 'MESSENGER · Approaching Venus', url: 'https://science.nasa.gov/photojournal/approaching-venus/' },
  ],
  assumptions:
    'A dense cloud deck hides the surface. Clouds near the equator move west at 3.325° per hour relative to the ground. The globe turns separately. Weather at other dates is illustrative.',
  modelSources: [
    { label: 'Mallama and Hilton · Visual phase curves', url: 'https://arxiv.org/abs/1808.01973' },
    { label: 'Visible brightness and superrotation', url: 'https://www.nature.com/articles/s41467-020-19385-6' },
  ],
  interpretation:
    'The ultraviolet contrast is enhanced in a cream visible-light palette. Most of the far side is reconstructed. The folds, wind shear, motion at depth and high haze are interpretations.',
}
