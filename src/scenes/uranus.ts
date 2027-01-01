import type { BodyResearch } from './sceneDefinition.js'

export const uranusResearch: BodyResearch = {
  artworkLabel: 'Uranus · November 2022 weather',
  observations:
    'Hubble’s maps from November 10, 2022 show two small clouds at the edge of a pale haze over the north pole. Voyager 2 saw the rings in silhouette against Uranus and measured how they dimmed distant stars.',
  observationSources: [
    { label: 'Hubble OPAL · NASA, ESA, A. A. Simon, M. H. Wong and team', url: 'https://doi.org/10.17909/T9G593' },
    { label: 'ESA/Hubble · November 2022 portrait', url: 'https://esahubble.org/images/heic2303i/' },
    { label: 'Voyager 2 · Rings against the clouds', url: 'https://science.nasa.gov/photojournal/rings-of-uranus-2/' },
    { label: 'Voyager 2 · Starlight through the rings', url: 'https://pds-rings.seti.org/voyager/pps/profiles.html' },
  ],
  assumptions:
    'The November weather rotates with Uranus at every date. SPICE sets the pole and sunlight. The Epsilon ring widens from about 20 to 97 km around an ellipse that turns independently of the clouds. We model nine finer rings as circles.',
  modelSources: [
    { label: 'Irwin et al. · Visible color and seasons', url: 'https://doi.org/10.1093/mnras/stad3761' },
    { label: 'French et al. · Ring orbits', url: 'https://arxiv.org/abs/2401.04634' },
    { label: 'Ring dimensions', url: 'https://pds-rings.seti.org/uranus/uranus_rings_table.html' },
  ],
  interpretation:
    'The pale blue-green color is approximate. Fine wisps and quiet weather south of 30° S are inferred. We enhance scattered light, especially on the finer rings. Follow Epsilon across the Milky Way. It turns dark where it blocks more light than it scatters toward you.',
}
