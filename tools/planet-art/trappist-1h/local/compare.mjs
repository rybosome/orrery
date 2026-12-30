/* global process, Buffer, console */
// Adapted from TRAPPIST-1 g / margin/compare.cjs.
// Decode PNG source precision, compare each RGB sample, and retain encoded and pixel hashes.
import fs from 'node:fs'
import path from 'node:path'
import { PNG } from 'pngjs'
import assert from 'node:assert/strict'
import { createHash } from 'node:crypto'
import reference from '../reference.json' with { type: 'json' }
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
  const imageChunks = []
  const exceptText = []
  for (let i = 8; i < bytes.length; ) {
    const next = i + 12 + bytes.readUInt32BE(i)
    const kind = bytes.toString('ascii', i + 4, i + 8)
    if (kind === 'IDAT') imageChunks.push(bytes.subarray(i + 8, next - 4))
    if (kind !== 'tEXt') exceptText.push(bytes.subarray(i, next))
    i = next
  }
  return {
    data,
    width,
    height,
    depth,
    hashes: {
      png: sha(bytes),
      chunksExcludingText: sha(Buffer.concat(exceptText)),
      compressedImage: sha(Buffer.concat(imageChunks)),
      decodedRGB: sha(rgb),
    },
  }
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
  assert.equal(changed, 0)
  return {
    hashes: image.hashes,
    changedRGBPixels: changed,
    maxSampleDifference: peak,
    meanAbsoluteError: total / (width * height * 3),
    pixelsAtLeastOneDisplayCode: visible,
  }
}
const report = {
  meshSHA256: settings(built).mesh,
  matchesReferenceGrid: settings(built).mesh === reference.localGrid,
  regeneratedSettingsMatch: true,
  width: original.width,
  height: original.height,
  depth: original.depth,
  original: original.hashes,
  diagnostics: Object.fromEntries(
    ['reverse', 'high', 'albedo', 'clay', 'overhead', 'close'].map((name) => [name, read(built, name + '.png').hashes]),
  ),
  rebuilt: compare(read(fresh)),
  reopened: compare(read(built, 'reopened.png')),
}
console.log(JSON.stringify(report, null, 2))
fs.writeFileSync(path.join(built, 'validation.json'), JSON.stringify(report, null, 2) + '\n')
