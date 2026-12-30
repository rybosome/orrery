/* global process */
// No color transform or resizing. Round each channel to the nearest display code into a compact RGB preview.
import fs from 'node:fs'
import path from 'node:path'
import { PNG } from 'pngjs'
const root = process.argv[2]
const folder = path.join(root, 'display')
fs.mkdirSync(folder, { recursive: true })
for (const file of ['matched', 'reverse', 'high', 'albedo', 'clay', 'overhead', 'close']) {
  const input = path.join(root, file + '.png')
  if (!fs.existsSync(input)) continue
  const { width, height, depth, data } = PNG.sync.read(fs.readFileSync(input), { skipRescale: true })
  const rgb = new PNG({ width, height })
  const d = depth === 16 ? 257 : 1
  for (let i = 0; i < data.length; i++) rgb.data[i] = Math.round(data[i] / d)
  fs.writeFileSync(path.join(folder, file + '.png'), PNG.sync.write(rgb, { colorType: 2 }))
}
