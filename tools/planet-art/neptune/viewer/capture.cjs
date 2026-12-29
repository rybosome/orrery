// Revisit actual paused Sol snapshots in a production build, including the sky and postprocessing.
const assert = require('node:assert/strict')
const fs = require('node:fs')
const path = require('node:path')
const { inflateRawSync } = require('node:zlib')
const { chromium } = require('@playwright/test')
const { PNG } = require('pngjs')
const views = require('./views.json')

const [base, output] = process.argv.slice(2)
assert(base && output, 'Pass the viewer origin and an output directory')
const target = path.resolve(__dirname, '../../../../docs/planet-art/neptune/benchmark/frames')
const decode = (link) => JSON.parse(inflateRawSync(Buffer.from(link.split('/').at(-1), 'base64url')))

// Pool channel errors on the lit globe. Use the same mask for both hemispheres.
function compare(image, ref) {
  const bins = new Uint32Array(256)
  let count = 0,
    sum = 0
  for (let i = 0; i < ref.length; i += 4) {
    if (Math.max(ref[i], ref[i + 1], ref[i + 2]) <= 35) continue
    for (let c = i; c < i + 3; c++) {
      const error = Math.abs(image[c] - ref[c])
      bins[error]++
      sum += error
      count++
    }
  }
  let n = 0
  const p95 = bins.findIndex((x) => (n += x) >= count * 0.95)
  return { mean: sum / count, p95 }
}

async function capture() {
  fs.mkdirSync(output, { recursive: true })
  const browser = await chromium.launch({ args: process.platform === 'darwin' ? ['--use-angle=metal'] : [] })
  try {
    const page = await browser.newPage({
      viewport: { width: 1440, height: 960 },
      deviceScaleFactor: 1,
      reducedMotion: 'reduce',
    })
    const errors = []
    page.on('pageerror', (e) => errors.push(e.message))
    page.on('console', (m) => {
      if (m.type() === 'error') errors.push(m.text())
    })
    const report = {}
    for (const [name, link] of Object.entries(views)) {
      const level = name.startsWith('far') ? 'medium' : 'full'
      const pair = ['color', 'optics'].map((field) => '/neptune-1989/' + level + '/' + field + '.png')
      await page.goto(new URL(link, base).href)
      const expand = page.getByRole('button', { name: 'Expand controls' })
      await expand.waitFor()
      await page.mouse.move(0, 0)
      await page.waitForFunction(
        (files) => files.every((file) => performance.getEntriesByType('resource').some((r) => r.name.endsWith(file))),
        pair,
      )
      // Allow the asynchronous decoder, upload and postprocessing to finish.
      await page.waitForTimeout(750)
      const canvas = await page.locator('.sceneCanvas').boundingBox()
      assert.deepEqual([canvas.width, canvas.height], [1406, 926])
      const frame = PNG.sync.read(await page.screenshot())
      const ref = PNG.sync.read(fs.readFileSync(path.join(target, name + '.png')))
      const { width, height } = ref
      const crop = new PNG({ width, height })
      PNG.bitblt(
        frame,
        crop,
        canvas.x + (canvas.width - width) / 2,
        canvas.y + (canvas.height - height) / 2,
        width,
        height,
        0,
        0,
      )
      fs.writeFileSync(path.join(output, name + '.png'), PNG.sync.write(crop))

      await expand.click()
      await page.getByRole('tab', { name: 'SYSTEM', exact: true }).click()
      await page.getByRole('button', { name: /Create snapshot URL/ }).click()
      const actual = decode((await page.locator('.advancedSnapshotUrlValue').innerText()).trim())
      const expected = decode(link)
      assert.equal(actual.focusBodyId, 'NEPTUNE')
      assert(Math.abs(actual.player.etSec - expected.player.etSec) < 0.051)
      assert.equal(actual.scale.cameraFovDeg, expected.scale.cameraFovDeg)
      assert.deepEqual(actual.rendering, expected.rendering)
      for (const [field, value] of Object.entries(expected.camera)) {
        const other = [actual.camera[field]].flat()
        assert(
          [value].flat().every((v, i) => Math.abs(v - other[i]) < 1e-7),
          field,
        )
      }
      report[name] = { level, etSec: actual.player.etSec, ...compare(crop.data, ref.data) }
      console.log(name, report[name])
    }
    fs.writeFileSync(path.join(output, 'comparison.json'), JSON.stringify(report, null, 2) + '\n')
    assert.deepEqual(errors, [])
    for (const [name, result] of Object.entries(report)) assert(result.p95 <= 2, name + ' differs from V89b')
  } finally {
    await browser.close()
  }
}
capture().catch((error) => {
  console.error(error)
  process.exitCode = 1
})
