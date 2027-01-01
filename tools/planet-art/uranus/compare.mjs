// Run while the full Uranus material preview is listening on loopback.
import assert from 'node:assert/strict'
import { readFileSync, readdirSync } from 'node:fs'
import { chromium } from '@playwright/test'
import { PNG } from 'pngjs'

const cameras = JSON.parse(readFileSync(new URL('./studio/views.json', import.meta.url)))
const rings = JSON.parse(readFileSync(new URL('./rings/studio/views.json', import.meta.url)))
const folder = new URL('../../../docs/planet-art/uranus/benchmark/', import.meta.url)
const ringFolder = new URL('../rings/', folder)
const port = Number(process.argv[2] ?? 47441)
assert(Number.isInteger(port) && port > 0 && port <= 65535)
const browser = await chromium.launch({ args: process.platform === 'darwin' ? ['--use-angle=metal'] : [] })
try {
  const page = await browser.newPage({ deviceScaleFactor: cameras.deviceScaleFactor, reducedMotion: 'reduce' })
  const errors = []
  page.on('pageerror', (e) => errors.push(e.message))
  page.on('console', (m) => {
    if (m.type() === 'error') errors.push(m.text())
  })
  await page.goto('http://127.0.0.1:' + port + '/src/planet-preview/body.html?view=review')
  await page.waitForSelector('body[data-state="ready"]')
  const resources = await page.evaluate(() =>
    performance.getEntriesByType('resource').map((e) => new URL(e.name).pathname),
  )
  assert(
    resources.some((p) => p.endsWith('/uranus-2022/full.png')),
    'Start the full Uranus preview',
  )
  assert(!resources.some((p) => p.endsWith('/uranus-ring-coverage.png')))
  // The M transit replaces the old thread-crop at the same camera. Keep
  // the other nine C22b portraits as independent weather references.
  const weather = readdirSync(folder).filter((file) => file.endsWith('.png') && file !== 'thread-crop.png')
  const scans = readdirSync(ringFolder).filter(
    (file) => file.endsWith('.png') && rings[file.slice(0, -4)].viewer === 'body',
  )
  assert.equal(weather.length, 9)
  assert.equal(scans.length, 8)
  for (const file of [...weather, ...scans]) {
    const name = file.slice(0, -4)
    const scan = scans.includes(file)
    const settings = scan ? rings[name].settings : cameras.preview[name].settings
    const { width, height, position, light } = scan ? settings : cameras.preview[name]
    await page.setViewportSize({ width, height })
    await page.waitForFunction(
      ([w, h]) => {
        const canvas = document.querySelector('canvas')
        return canvas.width === w && canvas.height === h
      },
      [width, height],
    )
    const { pose, png } = await page.evaluate(
      (s) => {
        const pose = window.planetPreview.setView(s)
        return { pose, png: document.querySelector('canvas').toDataURL().split(',')[1] }
      },
      { ...settings, sunDistanceKm: settings.sunDistanceKm },
    )
    for (const [actual, expected] of [
      [pose.position, position],
      [pose.light, light],
    ]) {
      assert(
        actual.every((v, i) => Math.abs(v - expected[i]) < 1e-7),
        name + ' camera or Sun moved',
      )
    }
    const target = PNG.sync.read(readFileSync(new URL(file, scan ? ringFolder : folder)))
    const view = PNG.sync.read(Buffer.from(png, 'base64'))
    for (const image of [view, target]) assert.deepEqual([image.width, image.height], [width, height])
    // Match the original review mask. Exclude pixels dark in both images.
    let count = 0,
      squares = 0
    const histogram = new Uint32Array(256)
    for (let i = 0; i < view.data.length; i += 4) {
      if (view.data[i + 1] < 3 && target.data[i + 1] < 3) continue
      for (let j = i; j < i + 3; j++) {
        const delta = Math.abs(view.data[j] - target.data[j])
        histogram[delta]++
        count++
        squares += delta * delta
      }
    }
    let n = 0
    const p95 = histogram.findIndex((bin) => (n += bin) >= 0.95 * count)
    const rms = Math.sqrt(squares / count)
    const peak = histogram.findLastIndex((bin) => bin > 0)
    console.log(name, 'RGB8 RMS', rms.toFixed(3), 'p95', p95, 'peak', peak)
    assert(count > 0 && rms < 2 && p95 <= 2, name + ' differs from ' + (scan ? 'M' : 'C22b'))
    if (scan) assert(peak <= 5, name + ' has a large local change in the rings')
  }
  assert.deepEqual(errors, [])
} finally {
  await browser.close()
}
