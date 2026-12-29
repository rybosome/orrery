// Compare the exact C3b illustration, the packed Cycles view and an Orrery body preview.
// PNGs are inputs to the audit only. No normalized images are saved as texture sources.
const fs = require('node:fs')
const path = require('node:path')
const { PNG } = require(process.env.PNGJS || 'pngjs')
const [reference, cycles, preview] = process.argv.slice(2)
if (!reference || !cycles) throw new Error('Pass C3b.png, Cycles matched.png and optionally an Orrery matched.png')
const round = (x) => Number(x.toFixed(4))
const mean = (a) => a.reduce((s, x) => s + x, 0) / a.length
const median = (a) => a.toSorted((x, y) => x - y)[a.length >> 1]
const channels = [0, 1, 2]
const station = JSON.parse(fs.readFileSync(path.resolve(__dirname, 'views.json'))).matched
const diameter = 1 / (Math.sqrt(station.distance ** 2 - 1) * Math.tan((station.fov * Math.PI) / 360))
const original = [626.738, 631.062, 1136.806]
function image(file, isOriginal) {
  const { width: w, height: h, data: p } = PNG.sync.read(fs.readFileSync(file))
  if (w !== h || (isOriginal && w !== 1254))
    throw new Error('Expected an uncropped matched square and the original C3b PNG')
  const disk = isOriginal ? original : [w / 2, h / 2, w * diameter]
  // All evaluations below use C3b pixel centers. Native frame conversion
  // interpolates code values in sRGB for perceptual comparisons only.
  function rgb(x, y, c) {
    const u = disk[0] + ((x + 0.5 - original[0]) * disk[2]) / original[2] - 0.5
    const v = disk[1] + ((y + 0.5 - original[1]) * disk[2]) / original[2] - 0.5
    const i = Math.floor(u),
      j = Math.floor(v),
      dx = u - i,
      dy = v - j
    if (i < 0 || j < 0 || i + 1 >= w || j + 1 >= h) return 0
    const k = 4 * (j * w + i) + c
    return (1 - dy) * ((1 - dx) * p[k] + dx * p[k + 4]) + dy * ((1 - dx) * p[k + 4 * w] + dx * p[k + 4 * w + 4])
  }
  return { w, h, disk, rgb }
}
const shots = { C3b: image(reference, true), Cycles: image(cycles, false) }
if (preview) shots.Orrery = image(preview, false)
const medians = {
  spine: [713, 444, 14],
  middle: [514, 603, 11],
  hook: [297, 770, 7],
  fan: [382, 875, 17],
  islet: [550, 847, 3],
  high: [786, 220, 32],
  low: [691, 955, 31],
  innerIce: [496, 770, 14],
  dusk: [266, 657, 11],
}
const anchors = {
  tip: [309, 780, 41],
  summits: [532, 850, 49],
  fork: [663, 566, 76],
  upperSpur: [402, 363, 54],
  divide: [748, 434, 60],
  east: [964, 782, 75],
}
function sample(pic, [x0, y0, r]) {
  return channels.map((c) => {
    const values = []
    for (let y = y0 - r; y <= y0 + r; ++y) for (let x = x0 - r; x <= x0 + r; ++x) values.push(pic.rgb(x, y, c))
    return Math.round(median(values))
  })
}
function shift(a, b, [x, y, r]) {
  // Locate the most similar green-channel pattern at small integer shifts.
  // Brightness offset and uniform contrast differences cancel in ZNCC.
  let best = -Infinity,
    offset
  for (let dy = -12; dy <= 12; dy++)
    for (let dx = -12; dx <= 12; dx++) {
      let n = 0,
        s = 0,
        t = 0,
        u = 0,
        v = 0,
        w = 0
      for (let j = y - r; j <= y + r; j += 2)
        for (let i = x - r; i <= x + r; i += 2) {
          const p = a.rgb(i, j, 1),
            q = b.rgb(i + dx, j + dy, 1)
          s += p
          t += q
          u += p * p
          v += q * q
          w += p * q
          n++
        }
      const z = (n * w - s * t) / Math.sqrt((n * u - s * s) * (n * v - t * t))
      if (z > best) {
        best = z
        offset = [dx, dy]
      }
    }
  return { dx: offset[0], dy: offset[1], distance: round(Math.hypot(...offset)), zncc: round(best) }
}
function compare(a, b) {
  const diffs = [[], [], []]
  for (const y of [265, 340, 900, 980])
    for (let x = 285; x <= 990; x += 65) {
      const X = ((x - original[0]) * 2) / original[2],
        Y = ((y - original[1]) * 2) / original[2]
      if (Math.hypot(X, Y) > 0.86 || sample(shots.C3b, [x, y, 7])[1] < 160) continue
      const pa = sample(a, [x, y, 7]),
        pb = sample(b, [x, y, 7])
      for (const c of channels) diffs[c].push(pb[c] - pa[c])
    }
  const registration = Object.fromEntries(Object.entries(anchors).map(([k, v]) => [k, shift(a, b, v)]))
  return {
    plains: {
      samples: diffs[0].length,
      meanSignedRGB: diffs.map((v) => round(mean(v))),
      meanAbsRGB: diffs.map((v) => round(mean(v.map(Math.abs)))),
    },
    registration,
    largestBestShift: Math.max(...Object.values(registration).map((row) => row.distance)),
  }
}
const result = {
  method:
    'sRGB display codes 0–255. Centers and inclusive half-widths in C3b pixels. Quiet sites are 15 × 15 medians over four rows, excluding radius >0.86 or a C3b green median below 160. Patch shifts maximize green-channel zero-mean normalized correlation within ±12 samples. Individual outlines can change within a window.',
  patchLocations: medians,
  registrationWindows: anchors,
  frames: Object.fromEntries(
    Object.entries(shots).map(([name, pic]) => [
      name,
      {
        width: pic.w,
        centerXYDiameter: pic.disk.map(round),
        medianRGB: Object.fromEntries(Object.entries(medians).map(([k, v]) => [k, sample(pic, v)])),
      },
    ]),
  ),
  CyclesFromC3b: compare(shots.C3b, shots.Cycles),
}
if (preview) {
  result.OrreryFromC3b = compare(shots.C3b, shots.Orrery)
  result.OrreryFromCycles = compare(shots.Cycles, shots.Orrery)
}
console.log(JSON.stringify(result, null, 2))
