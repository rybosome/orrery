/* global process, console */
// Compare recorded PNG payloads independently of Blender, retaining all bits.
import assert from 'node:assert/strict'
import { readFileSync } from 'node:fs'
import { join } from 'node:path'
import { createHash } from 'node:crypto'
import { PNG } from 'pngjs'
const root = process.argv[2]
const read = (id) => readFileSync(join(root, id + '.png'))

function payload(id) {
  const file = read(id)
  const text = {},
    data = createHash('sha256'),
    other = createHash('sha256')
  for (let pos = 8; pos < file.length; ) {
    const len = file.readUInt32BE(pos)
    const key = file.toString('ascii', pos + 4, pos + 8)
    const body = file.subarray(pos + 8, pos + 8 + len)
    if (key === 'IDAT') data.update(body)
    else if (key === 'tEXt') {
      const [label, content] = body.toString('latin1').split('\0', 2)
      text[label] = content
    } else other.update(file.subarray(pos, pos + 12 + len))
    pos += 12 + len
  }
  return { idat: data.digest('hex'), other: other.digest('hex'), text }
}
function compare(original, rerender) {
  const a = payload(original),
    b = payload(rerender)
  const keys = [...new Set([...Object.keys(a.text), ...Object.keys(b.text)])]
  return {
    originalIDAT: a.idat,
    reopenedIDAT: b.idat,
    sameIDAT: a.idat === b.idat,
    sameOtherChunks: a.other === b.other,
    changedTextFields: keys.filter((key) => a.text[key] !== b.text[key]),
  }
}

const [full, direct] = ['windowFull', 'direct/window'].map((id) => PNG.sync.read(read(id), { skipRescale: true }))
const { data, width, height, depth } = full
assert.deepEqual([direct.width, direct.height, direct.depth], [width, height, 16])
assert.equal(depth, 16)
const bright = (i) => (data[4 * i + 2] >> 8) - (data[4 * i] >> 8) > 7 && data[4 * i + 1] >> 8 > 130
let count = 0,
  nonzero = 0,
  maximumRGB = 0
const offsets = [-1, 0, 1]
for (let i = 0; i < width * height; i++) {
  if (!offsets.every((x) => offsets.every((y) => bright(i + x + y * width)))) continue
  const level = Math.max(...direct.data.subarray(4 * i, 4 * i + 3))
  count++
  maximumRGB = Math.max(maximumRGB, level)
  if (level > 0) nonzero++
}
assert.equal(count, JSON.parse(readFileSync(join(root, 'illumination.json'))).count)
console.log(
  JSON.stringify(
    {
      globe: compare('matched', 'reopen/reopened'),
      window: compare('window', 'reopen/window'),
      directLightSample: { count, nonzero, maximumRGB, depth },
    },
    null,
    2,
  ),
)
