/* global process, URL, document, window, Buffer, console */
// Capture the physical camera stations in the live material preview.
import assert from 'node:assert/strict'
import { resolve, join } from 'node:path'
import { chromium } from '@playwright/test'
import { files, color, normalScale } from './maps.mjs'
import { createInterface } from 'node:readline'
import { spawn } from 'node:child_process'
import { mkdir, writeFile, readFile } from 'node:fs/promises'
import { createHash } from 'node:crypto'
import { watchGraphics } from './probe.mjs'
import cameras from '../views.json' with { type: 'json' }
const [folder, selection = 'all', side = '1536'] = process.argv.slice(2)
const names = selection === 'all' ? [...Object.keys(cameras), 'window', 'linear'] : selection.split(',')
for (const name of names)
  assert(name === 'window' || name === 'linear' || Object.hasOwn(cameras, name), 'Unknown view ' + name)
const out = resolve(folder),
  metal = process.env.BACKEND === 'metal'
const server = spawn(process.execPath, ['scripts/planet-preview.mjs', '--body', 'g', '--phase', '52', '--no-open'], {
  stdio: ['ignore', 'pipe', 'inherit'],
})
const sha = (x) => createHash('sha256').update(x).digest('hex')
// Match the approved C3b 420 x 280 px crop with the actual perspective camera.
// Three offsets move the sampled frustum. Negative X moves the window to the left.
const cameraCrop = {
  ...cameras.matched,
  aspect: 1.5,
  fov: (360 / Math.PI) * Math.atan(280 / (1136.806 * Math.sqrt(cameras.matched.distance ** 2 - 1))),
}
const report = { color, normalScale, shots: {}, source: {} }
const release = () => {
  if (server.exitCode === null && !server.signalCode) server.kill()
}
process.once('SIGINT', release)
process.once('SIGTERM', release)
const polar = (lon, lat) => {
  const d = Math.PI / 180
  return [Math.cos(lon * d) * Math.cos(lat * d), Math.sin(lon * d) * Math.cos(lat * d), Math.sin(lat * d)]
}
const vdiff = (a, b) => Math.hypot(...a.map((x, i) => x - b[i]))
let browser, base
try {
  await mkdir(out, { recursive: true })
  for (const f of [
    'src/scene/BodyMesh.ts',
    'src/scenes/trappist1.ts',
    'src/planet-preview/bodyPreview.ts',
    'scripts/planet-preview.mjs',
  ])
    report.source[f] = sha(await readFile(f))
  for await (const line of createInterface({ input: server.stdout })) {
    if (line.startsWith('Planet preview: ')) {
      base = line.slice('Planet preview: '.length)
      break
    }
  }
  assert(base?.startsWith('http://127.0.0.1:'), 'Could not start the preview')
  browser = await chromium.launch({
    args: metal
      ? ['--enable-gpu', '--use-angle=metal', '--disable-software-rasterizer']
      : ['--use-angle=swiftshader', '--enable-unsafe-swiftshader'],
  })
  report.chromium = browser.version()
  async function capture() {
    const width = +side
    const page = await browser.newPage({ viewport: { width, height: width }, deviceScaleFactor: 1 })
    const errors = []
    page.on('pageerror', (e) => errors.push(e.message))
    page.on('console', (m) => {
      if (m.type() === 'error' || /CONTEXT_LOST|OUT_OF_MEMORY|Failed to load body/.test(m.text())) errors.push(m.text())
    })
    await page.addInitScript(watchGraphics)
    page.setDefaultTimeout(65000)
    const hashes = {}
    await page.route('**/*', async (r) => {
      const u = new URL(r.request().url())
      if (u.origin !== new URL(base).origin) return r.abort()
      const file = Object.values(files).find((f) => u.pathname.endsWith('/' + f.name))
      if (file) {
        const response = await r.fetch()
        hashes[file.name] = sha(await response.body())
        assert.equal(hashes[file.name], file.sha256)
        return r.fulfill({ response })
      }
      return r.continue()
    })
    try {
      await page.goto(base + '?view=review')
      await page.locator('body[data-state="ready"],body[data-state="error"]').waitFor()
      assert.equal(await page.getAttribute('body', 'data-state'), 'ready', await page.locator('#error').textContent())
      assert.equal(Object.keys(hashes).length, 3)

      const gl = await page.evaluate(() => {
        const ctx = document.querySelector('canvas').getContext('webgl2')
        const e = ctx.getExtension('WEBGL_debug_renderer_info')
        return {
          renderer: e && ctx.getParameter(e.UNMASKED_RENDERER_WEBGL),
          maxTex: ctx.getParameter(ctx.MAX_TEXTURE_SIZE),
          textures: window.__combReview.textures,
        }
      })
      if (metal) assert(/metal/i.test(gl.renderer) && !/swiftshader/i.test(gl.renderer))
      assert.equal(gl.textures.length, 3)
      report.material = { hashes, ...gl }
      for (const name of names) {
        const display = name === 'linear' ? 'calibrated' : 'shipped'
        const key = name === 'linear' ? 'matched' : name
        const { lon, lat, sunLon, sunLat, distance, fov, aspect } = key === 'window' ? cameraCrop : cameras[key]
        const latitude = Math.max(-89.9999, Math.min(89.9999, lat))
        const height = Math.round(width / aspect)
        await page.setViewportSize({ width, height })
        await page.locator('canvas[width="' + width + '"][height="' + height + '"]').waitFor()
        const data = await page.evaluate(
          (x) => {
            const view = window.planetPreview.setView(x)
            const url = document.querySelector('canvas').toDataURL()
            return { view, png: url.split(',')[1] }
          },
          {
            display,
            longitude: lon,
            latitude,
            distance,
            fov,
            sunLongitude: sunLon,
            sunLatitude: sunLat,
            etSec: 560649668.682,
            offsetX: key === 'window' ? ((233 + 210 - 626.738) * width) / 420 : 0,
            offsetY: key === 'window' ? ((661 + 140 - 631.062) * height) / 280 : 0,
          },
        )
        const { view } = data
        assert.equal(view.width, width)
        assert.equal(view.height, height)
        assert(
          vdiff(
            view.position.map((v) => v / distance),
            polar(lon, lat),
          ) < 2e-6,
        )
        assert(vdiff(view.light, polar(sunLon, sunLat)) < 1e-7)
        const filename = name + '.png'
        const bytes = Buffer.from(data.png, 'base64')
        await writeFile(join(out, filename), bytes)
        report.shots[filename] = { view, sha256: sha(bytes) }
        assert.deepEqual(errors, [])
        console.log(filename)
      }
    } finally {
      await page.close()
    }
  }
  await capture()
} finally {
  release()
  await browser?.close()
  await writeFile(join(out, 'preview.json'), JSON.stringify(report, null, 2) + '\n')
}
