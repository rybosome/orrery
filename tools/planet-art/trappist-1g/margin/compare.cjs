// Decode PNG source precision, compare each RGB sample, and retain encoded and pixel hashes.
const fs = require('node:fs'),
  path = require('node:path')
const { PNG } = require('pngjs')
const assert = require('node:assert/strict')
const { createHash } = require('node:crypto')
const sha = (data) => createHash('sha256').update(data).digest('hex')
const [built, fresh] = process.argv.slice(2)
const settings = (dir) => JSON.parse(fs.readFileSync(path.join(dir, 'settings.json'), 'utf-8'))
assert.deepEqual(settings(built), settings(fresh))
function read(dir, file = 'matched.png') {
  const bytes = fs.readFileSync(path.join(dir, file))
  const { width, height, depth, data } = PNG.sync.read(bytes, { skipRescale: true })
  const rgb = Buffer.alloc(width * height * 3 * (depth / 8))
  for (let i = 0, t = 0; i < data.length; i += 4)
    for (let k = 0; k < 3; k++) {
      if (depth === 16) {
        rgb.writeUInt16LE(data[i + k], t)
        t += 2
      } else rgb[t++] = data[i + k]
    }
  return { data, width, height, depth, hashes: { png: sha(bytes), decodedRGB: sha(rgb) } }
}
const original = read(built)
function compare(image) {
  const { depth, width, height, data } = original
  assert.deepEqual([image.width, image.height, image.depth], [width, height, depth])
  let changed = 0,
    peak = 0,
    total = 0,
    visible = 0
  for (let i = 0; i < data.length; i += 4) {
    let d = 0
    for (let k = 0; k < 3; k++) {
      const delta = Math.abs(image.data[i + k] - data[i + k])
      d = Math.max(d, delta)
      total += delta
    }
    if (d) changed++
    if (d >= (depth === 16 ? 257 : 1)) visible++
    peak = Math.max(peak, d)
  }
  assert(visible / (width * height) < 0.002)
  return {
    hashes: image.hashes,
    changedRGBPixels: changed,
    maxSampleDifference: peak,
    meanAbsoluteError: total / (width * height * 3),
    pixelsAtLeastOneDisplayCode: visible,
  }
}
const report = {
  meshSHA256: settings(built).mesh_sha256,
  regeneratedSettingsMatch: true,
  width: original.width,
  height: original.height,
  depth: original.depth,
  original: original.hashes,
  rebuilt: compare(read(fresh)),
  reopened: compare(read(built, 'reopened.png')),
}
console.log(JSON.stringify(report, null, 2))
fs.writeFileSync(path.join(built, 'validation.json'), JSON.stringify(report, null, 2) + '\n')
