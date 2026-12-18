import type { BodyResearch } from './sceneDefinition.js'
import type { GiantAppearance } from '../scene/GiantClouds.js'

const root = 'static/textures/planets/saturn-2025/'
const level = (name: string) => ({
  color: root + name + '/color.jpg',
  optics: root + name + '/optics.jpg',
  beam: root + name + '/rings.png',
})

/** Fixed OPAL epoch and angular occultation tables for the August 2025 reconstruction. */
export const saturnClouds: GiantAppearance = {
  colorScale: 1.2,
  maps: { preview: level('preview'), medium: level('medium'), full: level('full') },
}

export const saturnResearch: BodyResearch = {
  artworkLabel: 'Saturn · August 2025 weather',
  observations:
    'The belts follow Hubble OPAL observations of August 29, 2025. Ring structure follows Cassini UVIS stellar occultations. Cassini ISS images guide the visible brightness and color.',
  observationSources: [
    { label: 'Hubble OPAL · NASA, ESA, A. A. Simon, M. H. Wong and team', url: 'https://doi.org/10.17909/T9G593' },
    { label: 'Cassini UVIS stellar occultations', url: 'https://pds-rings.seti.org/cassini/uvis/' },
    { label: 'Cassini ISS · Imaging Team', url: 'https://pds-rings.seti.org/cassini/iss/calibration.html' },
  ],
  assumptions:
    'Clouds and seasonal colors stay fixed in Saturn’s rotating frame at every date. The system barycenter supplies position. The Sun and pole follow SPICE, so ring opening and shadows change with time.',
  modelSources: [
    { label: 'Dyudina et al. · Saturn phase law', url: 'https://doi.org/10.3847/0004-637X/822/2/76' },
    {
      label: 'Cassini ISS · A Full Sweep of Saturn’s Rings',
      url: 'https://science.nasa.gov/photojournal/a-full-sweep-of-saturns-rings/',
    },
    { label: 'Ring boundaries', url: 'https://pds-rings.seti.org/saturn/saturn_rings_table.html' },
  ],
  interpretation:
    'Amber belts and pearl haze use enhanced visible color. The poles, obscured clouds and small eddies include reconstruction. The rings average particle structure around each orbit. Scattered light and mutual illumination are approximate.',
}
