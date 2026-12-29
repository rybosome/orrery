import type { BodyResearch } from './sceneDefinition.js'

export const uranusResearch: BodyResearch = {
  artworkLabel: 'Uranus · November 2022 weather',
  observations:
    'Hubble’s maps from November 10, 2022 show a pale haze over the north pole. Two small clouds sit near its edge.',
  observationSources: [
    { label: 'Hubble OPAL · NASA, ESA, A. A. Simon, M. H. Wong and team', url: 'https://doi.org/10.17909/T9G593' },
    { label: 'ESA/Hubble · November 2022 portrait', url: 'https://esahubble.org/images/heic2303i/' },
  ],
  assumptions:
    'The November weather rotates with Uranus at every date. SPICE sets the pole and sunlight. The haze stays in the north even when the southern hemisphere faces the Sun.',
  modelSources: [
    { label: 'Irwin et al. · Visible color and seasons', url: 'https://doi.org/10.1093/mnras/stad3761' },
    { label: 'Ring dimensions', url: 'https://pds-rings.seti.org/uranus/uranus_rings_table.html' },
  ],
  interpretation:
    'The pale blue-green color approximates the view in visible light. The fine wisps and the quiet weather south of 30° S are inferred. The ten narrow rings follow circular paths of constant width.',
}
