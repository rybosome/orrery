// Run from the checkout after starting both preview servers.

const { chromium } = require('@playwright/test'),
  { PNG } = require('pngjs'),
  fs = require('fs'),
  { join } = require('path'),
  assert = require('assert/strict'),
  { inflateRawSync } = require('zlib')
const [out, mode, ...keys] = process.argv.slice(2),
  port = Number(process.env.PORT || 4410)
assert(
  out && ['sol', 'preview', 'calibrated', 'isolate'].includes(mode),
  'Usage: node capture.cjs OUTPUT MODE [STATION ...]',
)
const poses = require('./stations.json').stations
const save = (p, b) => {
  fs.mkdirSync(join(out, p, '..'), { recursive: true })
  fs.writeFileSync(join(out, p), b)
}
const parse = (s) => JSON.parse(inflateRawSync(Buffer.from(s.split('/').at(-1), 'base64url')))
const server = 'http://127.0.0.1:'
const errors = [],
  warnings = [],
  frames = {}
const resolved = mode === 'sol' ? 'sol' : mode
;(async () => {
  const browser = await chromium.launch({
    args: [
      '--use-angle=' + (process.env.ANGLE || (process.platform === 'darwin' ? 'metal' : 'swiftshader')),
      '--disable-dev-shm-usage',
      '--enable-unsafe-swiftshader',
    ],
  })
  try {
    const page = await browser.newPage({
      deviceScaleFactor: 1,
      reducedMotion: 'reduce',
    })
    page.on('pageerror', (err) => {
      errors.push(String(err))
      console.error(String(err).slice(0, 500))
    })
    page.on('console', (m) => {
      if (m.type() === 'error') {
        errors.push(m.text())
        console.error(m.text().slice(0, 1200))
      } else if (m.type() === 'warning') warnings.push(m.text().slice(0, 200))
    })
    page.on('response', (r) => {
      if (!r.ok() && r.status() !== 304) errors.push([r.url(), r.status()])
    })
    const gl = await page.evaluate(() => {
      const gl = document.createElement('canvas').getContext('webgl2'),
        ex = gl.getExtension('WEBGL_debug_renderer_info')
      return gl.getParameter(ex ? ex.UNMASKED_RENDERER_WEBGL : gl.RENDERER)
    })

    const log = () =>
      save(mode + '.json', JSON.stringify({ browser: browser.version(), gl, port, frames, errors, warnings }, null, 2))
    console.log(gl)
    if (mode !== 'sol') {
      await page.goto(server + (port + 3) + '/src/planet-preview/body.html?view=review')
      await page.waitForSelector('body[data-state="ready"]', {
        timeout: 15000,
      })
    }
    if (mode !== 'sol')
      for (const [k, s] of Object.entries(require('./studio/additional.json'))) {
        poses[k] = {
          studyRollDeg: s.rollFromNorthTowardEast,
          real: {},
          solCanvasPx: [],
          cropXYWH: [0, 0, s.width, s.height],
          preview: {
            longitude: s.lonE,
            latitude: s.latCentric,
            distance: s.distanceEquatorial,
            sunLongitude: s.sunLon,
            sunLatitude: s.sunLat,
            offsetX: s.offsetX,
            offsetY: s.offsetY,
            fov: s.fovBeforeCrop,
            etSec: 0,
          },
        }
      }
    const names = keys.length ? keys : Object.keys(poses)
    for (let key of names) {
      assert(Object.hasOwn(poses, key), 'Unknown station ' + key)
      const s = poses[key],
        [width, height] = s.solCanvasPx
      const [dx, dy, w, h] = s.cropXYWH
      if (mode !== 'sol') {
        await page.setViewportSize({ width: w, height: h })
        await page.waitForFunction(
          ([w, h]) => {
            const c = document.querySelector('canvas')
            return c.width === w && c.height === h
          },
          [w, h],
          { timeout: 5000 },
        )
        const layers =
          mode === 'isolate'
            ? [
                'all',
                'direct',
                'indirect',
                'rings',
                'atmosphere',
                'ringShadow',
                'planetShadow',
                'transmission',
                'reflection',
                'through',
                'intrinsic',
                'haze',
                'clear',
                'coverage',
                'opticalDepth',
                'upper',
                'deep',
              ]
            : ['all']
        for (let layer of layers) {
          const settings = {
            ...s.preview,
            roll: s.studyRollDeg,
            layer,
            display: mode === 'calibrated' ? 'calibrated' : 'shipped',
            sunDistanceKm: s.real.rangeKm,
          }
          const { info, img } = await page.evaluate((v) => {
            const info = window.planetPreview.setView(v)
            return {
              info,
              img: document.querySelector('canvas').toDataURL().split(',')[1],
            }
          }, settings)
          const name = key + (mode === 'isolate' ? '-' + layer : '')
          frames[name] = info
          save(mode + '/' + name + '.png', Buffer.from(img, 'base64'))
        }
      } else {
        // Three astronomical off-axis crops exceed device framebuffer limits.
        // Restore and verify these links at ordinary size, recording only the screen.
        const crop = width * height <= 18000000
        await page.setViewportSize(crop ? { width: width + 34, height: height + 34 } : { width: 1440, height: 960 })
        await page.goto(server + port + s.link)
        const expand = page.getByRole('button', { name: 'Expand controls' })
        await expand.waitFor({ timeout: 15000 })
        // Use the actual projected globe size at these fixed desktop cameras.
        // The three uncropped oversized poses only require successful restoration.
        const diameter = (2 * s.focalPx) / Math.sqrt(s.preview.distance ** 2 - 1)
        const tier = !crop || diameter < 100 ? 'preview' : diameter >= 512 ? 'full' : 'medium'
        await page.waitForFunction(
          (tier) =>
            ['color.jpg', 'optics.jpg', 'rings.png'].every((x) =>
              performance.getEntriesByType('resource').some((e) => e.name.endsWith('/saturn-2025/' + tier + '/' + x)),
            ),
          tier,
          { timeout: 25000 },
        )
        await page.waitForTimeout(950)
        const assets = await page.evaluate(() =>
          performance
            .getEntriesByType('resource')
            .filter((e) => e.name.includes('/saturn-2025/'))
            .map((e) => [e.name.split('saturn-2025/')[1], e.responseEnd, e.transferSize]),
        )
        const bb = await page.locator('.sceneCanvas').boundingBox()

        const orig = await page.screenshot()
        save('screen/' + key + '.png', orig)
        if (crop) {
          assert.equal(bb.width, width)
          assert.equal(bb.height, height)
          const plate = new PNG({ width: w, height: h })
          PNG.bitblt(PNG.sync.read(orig), plate, bb.x + dx, bb.y + dy, w, h, 0, 0)
          save('sol/' + key + '.png', PNG.sync.write(plate))
        }
        await expand.click()
        await page.getByRole('tab', { name: 'SYSTEM', exact: true }).click()
        await page.getByRole('button', { name: /Create snapshot URL/ }).click()
        const restored = parse((await page.locator('.advancedSnapshotUrlValue').innerText()).trim())
        const doc = parse(s.link)
        assert.deepEqual(restored.rendering, doc.rendering)
        assert.equal(restored.focusBodyId, 'SATURN')
        assert(Math.abs(restored.player.etSec - doc.player.etSec) < 0.05)
        for (const [k, v] of Object.entries(doc.camera))
          for (const [i, n] of [v].flat().entries()) assert(Math.abs([restored.camera[k]].flat()[i] - n) < 1e-7)
        assert(Math.abs(restored.scale.cameraFovDeg - doc.scale.cameraFovDeg) < 1e-7)
        frames[key] = {
          canvas: bb,
          crop: crop ? s.cropXYWH : null,
          restored,
          assets,
        }
      }
      console.log(mode, key, w, h)
      log()
      assert.deepEqual(errors, [])
    }
  } finally {
    await browser.close()
  }
})()
