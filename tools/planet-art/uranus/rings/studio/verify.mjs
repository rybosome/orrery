// Compare decoded foreground and opacity. EXR timestamps can differ between renders.
import assert from 'node:assert/strict'
import { createHash } from 'node:crypto'
import { readFileSync } from 'node:fs'
import { join } from 'node:path'
import { FloatType } from 'three'
import { EXRLoader } from 'three/examples/jsm/loaders/EXRLoader.js'

const expected = {
  arrival: '268911950fcc30041c6e91b023f281eb1ae3c66b0d6de4c982e8a9f90fc739f5',
  north150: '1208529dfc1fced823f008eaef34745554cecf83b5b71af9e98e00cb9824b53d',
  shadow: 'd35af890718e4c0c001a55cfb269f1af649fca67da0dd3479c0df12acbbb71ee',
}
const [directory, ...names] = process.argv.slice(2)
if (!directory) throw new Error('Supply the studio output directory')
const audit = JSON.parse(readFileSync(join(directory, 'audit.json'), 'utf8'))
assert.equal(Object.keys(audit.frames).length, 173)
const loader = new EXRLoader().setDataType(FloatType)
for (const name of names.length ? names : Object.keys(expected)) {
  assert(Object.hasOwn(expected, name), 'Unknown reference render')
  const bytes = readFileSync(join(directory, 'linear', name + '.exr'))
  const { width, height, data } = loader.parse(bytes.buffer.slice(bytes.byteOffset, bytes.byteOffset + bytes.length))
  assert.deepEqual([width, height], audit.frames[name].size)
  const digest = createHash('sha256').update(data).digest('hex')
  assert.equal(digest, expected[name], name + ' decoded channel digest')
  console.log(name, width, height, digest)
}
