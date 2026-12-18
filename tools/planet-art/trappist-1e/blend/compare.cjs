// Read PNG samples without reducing 16-bit color. Compare raw RGB only.
const fs = require('node:fs')
const { PNG } = require(process.env.PNGJS || 'pngjs')
const assert = require('node:assert/strict')
const [one, two] = process.argv.slice(2).map((file) => PNG.sync.read(fs.readFileSync(file), { skipRescale: true }))
const { width, height, depth } = one
assert.deepEqual([width, height, depth], [two.width, two.height, two.depth])
let changed = 0,
  worst = 0,
  abs = 0,
  squared = 0,
  over = 0
for (let i = 0; i < one.data.length; i += 4) {
  let d = 0
  for (let c = 0; c < 3; c++) {
    const diff = Math.abs(one.data[i + c] - two.data[i + c])
    d = Math.max(d, diff)
    abs += diff
    squared += diff * diff
  }
  worst = Math.max(worst, d)
  if (d) changed++
  if (d >= (depth === 16 ? 257 : 1)) over++
}
const n = width * height * 3
console.log(
  JSON.stringify(
    {
      width,
      height,
      depth,
      changed,
      maxError: worst,
      meanAbsError: abs / n,
      rmsError: Math.sqrt(squared / n),
      pixelsAtLeastOneVisibleCode: over,
    },
    null,
    2,
  ),
)
