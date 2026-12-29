// Flat linear controls isolate the light transfer at the same camera poses.
import { PNG } from 'pngjs'
import { writeFileSync, mkdirSync } from 'node:fs'
import { join } from 'node:path'
const dir = process.argv[2]
mkdirSync(dir)
for (const [k, rgb] of [
  ['weather', [0.981 / 1.6, 0.944 / 1.6, 0.838 / 1.6]],
  ['optics', [0.5, 0.5, 0.5]],
]) {
  const map = new PNG({ width: 512, height: 256 })
  for (let i = 0; i < map.data.length; i += 4) map.data.set([...rgb.map((c) => Math.round(c * 255)), 255], i)
  writeFileSync(join(dir, k + '.png'), PNG.sync.write(map))
}
