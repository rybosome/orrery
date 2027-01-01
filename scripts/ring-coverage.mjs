import { strict as assert } from 'node:assert'
import { createHash } from 'node:crypto'
import { readFileSync, writeFileSync } from 'node:fs'
import { PNG } from 'pngjs'

// Rebuild the historical profiles, including the C22b Uranus transit.
// Current Uranus renders use src/scene/uranusRings.glsl.
// At repo root, pass the unmodified NASA PDS table to:
// node scripts/ring-coverage.mjs /path/to/UVIS_HSP_2008_359_BETCRU_I_TAU10KM.TAB
// https://pds-rings.seti.org/holdings/volumes/COUVIS_8xxx/COUVIS_8001/data/UVIS_HSP_2008_359_BETCRU_I_TAU10KM.TAB
const table = readFileSync(process.argv[2])
assert.equal(
  createHash('sha256').update(table).digest('hex'),
  '8ed77a2d2fd32bd5cdce3fb83b706d11f6b0334e793563fbdbbad5fed534943a',
)

// The PDS Ring-Moon Systems tables give nominal bounds in km from the center.
// Saturn uses the measured Cassini UVIS beta Cru ingress of 2008-12-24.
// The 10 km samples are centered bins. Include partial bins at both edges.
const samples = []
for (const row of table.toString('ascii').trim().split('\n')) {
  const [r, , , , tau, ceiling, , , , , , flag] = row.split(',').map(Number)
  if (r + 5 <= 74491 || r - 5 >= 136770) continue
  assert(flag === 0 && tau !== -1 && ceiling > 0)
  samples.push([r, Math.max(0, Math.min(tau, ceiling))])
}

// Spacing varies by hundredths of a km. Split at the measured midpoints.
const saturn = samples.map(([r, tau], i) => [
  i ? (samples[i - 1][0] + r) / 2 : r - 5,
  i + 1 < samples.length ? (samples[i + 1][0] + r) / 2 : r + 5,
  tau,
])

// Radius, width and representative normal optical depth for the narrow dense rings.
// https://pds-rings.seti.org/uranus/uranus_rings_table.html
// Circularized. Epsilon uses the midpoint of its quoted range (0.5–2.3).
const uranus = [
  [41838, 1.53, 0.3], // Six
  [42234, 2.28, 0.5], // Five
  [42571, 2.33, 0.3], // Four
  [44718, 8.46, 0.4], // Alpha
  [45661, 9.49, 0.3], // Beta
  [47176, 1.6, 0.4], // Eta
  [47627, 2.15, 0.3], // Gamma
  [48300, 4.6, 0.5], // Delta
  [50024, 2.3, 0.1], // Lambda
  [51149, 58.1, 1.4], // Epsilon
].map(([r, w, tau]) => [r - w / 2, r + w / 2, tau])

function save(id, lo, hi, bins) {
  const width = 4096
  const dx = (hi - lo) / width
  const alpha = new Float64Array(width)
  let last = -Infinity
  for (const [a, b, tau] of bins) {
    const left = (a - lo) / dx
    const right = (b - lo) / dx
    assert(left >= last)
    last = right
    // Integrate blocked fraction, even when a ring is narrower than a texel.
    // Averaging optical depth first would artificially darken thin features.
    for (let x = Math.max(0, Math.floor(left)); x < Math.min(width, right); ++x) {
      const fraction = Math.min(right, x + 1) - Math.max(left, x)
      alpha[x] += fraction * -Math.expm1(-tau)
    }
  }

  const png = new PNG({ width, height: 1 })
  for (let i = 0; i < width; i++) {
    const v = Math.round(255 * alpha[i])
    png.data.set([v, v, v, 255], i * 4)
  }
  const image = PNG.sync.write(png, { colorType: 0 })
  writeFileSync('public/static/textures/planets/' + id + '-ring-coverage.png', image)
}

save('saturn', 74491, 136770, saturn)
save('uranus', 41500, 51500, uranus)
