import { readFileSync, writeFileSync } from 'node:fs'
import jpeg from 'jpeg-js'

// Bake the instrument's green intensity response once, off the rendering path.
// Source and license in docs/star-atlas.md.
const image = jpeg.decode(readFileSync(process.argv[2]))
const { data, width, height } = image
const response = Array.from({ length: 256 }, (_, i) => {
  const v = Math.max(0, (i - 7) / 240)
  return [211 * v ** 2.1 + 25 * v, 265 * v ** 1.04, 204 * v ** 1.11 + 36 * v ** 4]
})
for (let i = 0; i < data.length; i += 4) {
  const x = (i / 4) % width,
    y = Math.floor(i / 4 / width)
  const edge = Math.min(1, x / 95, y / 95, (width - x) / 95, (height - y) / 95)
  const rgb = response[(data[i] + 2 * data[i + 1] + data[i + 2]) >> 2]
  for (let j = 0; j < 3; j++) data[i + j] = Math.min(255, Math.round(edge * rgb[j]))
}
writeFileSync('public/static/atlas/milky-way.jpg', jpeg.encode(image, 91).data)
