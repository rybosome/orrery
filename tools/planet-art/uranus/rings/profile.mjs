// Reconstruct the fractional Epsilon profile from recorded Voyager 2 PPS depths.
// Optional argument: original PDS VG_2801/EASYDATA/KM001 directory, unmodified.
import assert from 'node:assert/strict'
import { createHash } from 'node:crypto'
import { readFileSync } from 'node:fs'
import { join } from 'node:path'

const read = (path) => readFileSync(new URL(path, import.meta.url), 'utf8')
const { epsilon } = JSON.parse(read('M.json'))
const cuts = JSON.parse(read(epsilon.source))
for (const { code, tableSha256, firstCenterKm, normalDepth } of cuts) {
  if (process.argv[2]) {
    const bytes = readFileSync(join(process.argv[2], code + '.TAB'))
    assert.equal(createHash('sha256').update(bytes).digest('hex'), tableSha256)
    const rows = bytes
      .toString('ascii')
      .trim()
      .split('\n')
      .map((row) => row.split(',').map(Number))
    const start = rows.findIndex(([r]) => r === firstCenterKm)
    assert(start >= 0)
    for (const [j, tau] of normalDepth.entries()) {
      assert.equal(rows[start + j][0], firstCenterKm + j)
      assert.equal(rows[start + j][3], tau)
    }
  }
  // A PDS median of 99 flags saturation. Treat that bin as fully opaque
  // for this integral. Only the two unsaturated egress cuts set the shapes.
  const blocked = normalDepth.reduce((sum, t) => sum + (t === 99 ? 1 : -Math.expm1(-t)), 0)
  console.log(code, normalDepth.length, 'km wide,', blocked.toFixed(2), 'km opaque equivalent')
}

function template(code) {
  const { normalDepth: tau } = cuts.find((c) => c.code === code)
  assert(tau.every((t) => t >= 0 && t < 99))
  const n = tau.length
  const mean = tau.reduce((a, b) => a + b, 0) / n
  return Array.from({ length: 32 }, (_, i) => {
    // Integrate the overlap with each one-kilometre bin, inside out.
    const area = tau.reduce((sum, t, j) => {
      const overlap = Math.min((i + 1) / 32, (j + 1) / n) - Math.max(i / 32, j / n)
      return sum + t * Math.max(0, overlap)
    }, 0)
    return Number(((area * 32) / mean).toFixed(7))
  })
}
const narrow = template('PU1P01EE')
const broad = template('PU2P01EE')
assert.deepEqual(narrow, epsilon.narrow)
assert.deepEqual(broad, epsilon.broad)
const shader = read('../../../../src/scene/uranusRings.glsl')
const table = shader.match(/const vec2 depths\[32\]\s*=\s*vec2\[32\]\(([\s\S]+?)\);/)[1]
const pairs = [...table.matchAll(/vec2\(\s*([\d.]+),\s*([\d.]+)\s*\)/g)].map(([, a, b]) => [Number(a), Number(b)])
assert.deepEqual(
  pairs,
  narrow.map((v, i) => [v, broad[i]]),
)
console.log('All 32 pairs match the WebGL and Cycles inputs.')
