// Rebuild from the checked-in Orrery captures with node scripts/compare-portraits.mjs.
import { mkdirSync, readFileSync, writeFileSync } from 'node:fs'
import jpeg from 'jpeg-js'
import { PNG } from 'pngjs'
import { downsamplePlanetMap } from './planet-mips.mjs'

const output = 'public/static/compare'
mkdirSync(output, { recursive: true })

function portrait(name, image, cx, cy, diameter) {
  const square = new PNG({ width: diameter, height: diameter })
  PNG.bitblt(image, square, cx - diameter / 2, cy - diameter / 2, diameter, diameter, 0, 0)
  const globe = downsamplePlanetMap(square, { width: 352, format: 'srgb' })
  writeFileSync(`${output}/${name}.jpg`, jpeg.encode(globe, 86).data)
}

// The two screenshot sizes have different on-screen disk diameters.
for (const letter of 'bcdefgh') {
  const name = `trappist-1${letter}`
  const image = PNG.sync.read(readFileSync(`docs/${name}.png`))
  const diameter = image.height === 960 ? 740 : 692
  portrait(name, image, image.width / 2, image.height / 2, diameter)
}

// The rightmost panel of each Kepler-47 benchmark is the in-engine render.
for (const letter of 'bdc') {
  const name = `kepler-47${letter}`
  const image = jpeg.decode(readFileSync(`docs/planet-art/${name}/benchmark.jpg`))
  portrait(name, image, 1052, 265, 378)
}
