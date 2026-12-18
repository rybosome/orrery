const fs = require('fs'),
  { join } = require('path'),
  { inflateRawSync } = require('zlib')
const r = require('module').createRequire(process.cwd() + '/package.json'),
  { chromium } = r('@playwright/test'),
  { PNG } = r('pngjs')
const [out, mode, ...keys] = process.argv.slice(2)
if (!out || !['preview', 'app', 'focus'].includes(mode) || !keys.length)
  throw new Error('Expected OUT (preview|app|focus) (all|phot|STATION ...) from the checkout root')
const routes = JSON.parse(fs.readFileSync(join(out, 'routes.json')))
if (keys[0] === 'phot' && mode !== 'preview') throw Error('The photometric sequence uses the calibrated preview')
const server = 'http://127.0.0.1:' + (process.env.APP_PORT || 4370),
  lab = 'http://127.0.0.1:' + (process.env.PREV_PORT || 4373)
const pageLog = [],
  errors = [],
  warnings = []
let hardware
const write = (name, bytes) => {
  fs.mkdirSync(join(out, name, '..'), { recursive: true })
  fs.writeFileSync(join(out, name), bytes)
}
const record = () =>
  write(mode + '-' + keys[0] + '.json', JSON.stringify({ pageLog, errors, warnings, hardware }, null, 2))
const selection =
  keys[0] === 'all'
    ? Object.keys(routes).filter(
        (k) => !k.startsWith('phot') && (mode === 'preview' || (!k.startsWith('detail') && k !== 'glance')),
      )
    : keys[0] === 'phot'
      ? Object.keys(routes).filter((k) => k.startsWith('phot'))
      : keys
if (!selection.every((key) => Object.hasOwn(routes, key))) throw new Error('Invalid station')
if (mode === 'app' && selection.some((key) => key.startsWith('phot') || key.startsWith('detail') || key === 'glance'))
  throw Error('Select disk or regional app stations only')
;(async () => {
  const browser = await chromium.launch({
    args: [
      '--use-angle=' + (process.env.ANGLE || (process.platform === 'darwin' ? 'metal' : 'swiftshader')),
      '--disable-dev-shm-usage',
    ],
  })
  try {
    const p = await browser.newPage({
      deviceScaleFactor: 1,
      reducedMotion: 'reduce',
    })
    hardware = await p.evaluate(() => {
      const gl = document.createElement('canvas').getContext('webgl2')
      if (!gl) throw Error('WebGL 2 is unavailable')
      const ext = gl.getExtension('WEBGL_debug_renderer_info')
      return ext ? gl.getParameter(ext.UNMASKED_RENDERER_WEBGL) : gl.getParameter(gl.RENDERER)
    })
    console.log(hardware)
    p.on('pageerror', (e) => errors.push(e.message))
    p.on('console', (m) => {
      if (m.type() === 'error') errors.push(m.text().slice(0, 340))
      if (m.type() === 'warning') warnings.push(m.text().slice(0, 340))
    })
    p.on('response', (r) => {
      if (!r.ok() && r.status() !== 304) errors.push([r.url(), r.status()])
    })
    const button = (name) => p.getByRole('button', { name }),
      expand = button('Expand controls')
    const tab = async (name) => p.getByRole('tab', { name, exact: true }).click()
    async function ready(full = true) {
      const maps = full
        ? ['full/color.jpg', 'full/wake.jpg', 'medium/optics.jpg']
        : ['medium/color.jpg', 'medium/optics.jpg']
      await p.waitForFunction(
        (paths) =>
          paths.every((path) =>
            performance.getEntriesByType('resource').some((e) => e.name.includes('/jupiter-2019/' + path)),
          ),
        maps,
        { timeout: 30000 },
      )
      // Preserve the settle interval used in the v05 comparison, including the frame transition.
      await p.waitForTimeout(950)
    }
    if (mode === 'preview') {
      await p.goto(lab + '/src/planet-preview/body.html?view=review')
      await p.waitForSelector('body[data-state="ready"]')
      for (const key of selection) {
        const { view, w, h } = routes[key]
        await p.setViewportSize({ width: w, height: h })
        await p.waitForFunction(
          ([w, h]) => {
            const c = document.querySelector('canvas')
            return c.width === w && c.height === h
          },
          [w, h],
        )
        const layers = key.startsWith('phot')
          ? ['linear']
          : /^(track|detail)/.test(key)
            ? ['linear', 'clear']
            : key === 'matched'
              ? ['shipped', 'linear', 'deep', 'upper', 'coverage', 'opticalDepth', 'intrinsic', 'clear', 'haze']
              : ['shipped', 'linear']
        for (const name of layers) {
          const settings = {
            ...view,
            display: name === 'shipped' ? 'shipped' : 'calibrated',
            layer: ['linear', 'shipped'].includes(name) ? 'all' : name,
          }
          const result = await p.evaluate((settings) => {
            let info = window.planetPreview.setView(settings)
            const c = document.querySelector('canvas')
            return {
              info,
              w: c.width,
              h: c.height,
              img: c.toDataURL().split(',')[1],
            }
          }, settings)
          const { img, ...stats } = result
          if (stats.w !== w || stats.h !== h) throw Error(JSON.stringify(stats))
          pageLog.push({ key, name, settings, stats })
          write('preview/' + key + '-' + name + '.png', Buffer.from(img, 'base64'))
        }
        console.log(key)
        record()
      }
    } else if (mode === 'app') {
      for (const key of selection) {
        const { w, h, screen, view, link } = routes[key]
        const width = Math.max(1150, w + 440)
        await p.setViewportSize({ width: width + 34, height: screen + 34 })
        await p.goto(server + link)
        await expand.waitFor()
        await ready()
        if (await p.getByText('Invalid shared snapshot URL', { exact: false }).count()) throw Error('bad URL')
        const rect = await p.locator('.sceneCanvas').boundingBox()
        const img = await p.screenshot()
        write('viewer/' + key + '.png', img)
        const src = PNG.sync.read(img),
          crop = new PNG({ width: w, height: h })
        const x = Math.round(rect.x + (rect.width - w) / 2 + view.offsetX),
          y = Math.round(rect.y + (rect.height - h) / 2 + view.offsetY)
        PNG.bitblt(src, crop, x, y, w, h, 0, 0)
        write('app/' + key + '.png', PNG.sync.write(crop))
        const entries = await p.evaluate(() =>
          performance
            .getEntriesByType('resource')
            .filter((e) => e.name.includes('jupiter-2019'))
            .map((e) => e.toJSON()),
        )
        let restored
        if (['matched', 'phase135', 'north', 'vortex'].includes(key)) {
          await expand.click()
          await tab('SYSTEM')
          await button(/Create snapshot URL/).click()
          restored = JSON.parse(
            inflateRawSync(
              Buffer.from(
                (await p.locator('.advancedSnapshotUrlValue').innerText()).trim().split('/').pop(),
                'base64url',
              ),
            ),
          )
          const desired = routes[key].doc
          if (
            restored.focusBodyId !== 'JUPITER' ||
            Math.abs(restored.player.etSec - view.etSec) > 0.05 ||
            Math.abs(restored.scale.cameraFovDeg - desired.scale.cameraFovDeg) > 1e-7
          )
            throw Error('restore failed')
          for (const [key, val] of Object.entries(desired.camera))
            if ([val].flat().some((x, i) => Math.abs(x - [restored.camera[key]].flat()[i]) > 1e-7))
              throw Error('Camera restore failed: ' + key)
        }
        console.log(
          key,
          rect,
          entries.map((e) => e.encodedBodySize),
        )
        pageLog.push({ key, rect, x, y, entries, restored })
        record()
      }
    } else if (mode === 'focus') {
      for (let [name, width, height] of [
        ['desktop', 1440, 960],
        ['phone', 390, 844],
      ]) {
        await p.setViewportSize({ width, height })
        await p.goto(server + '/sol')
        await expand.click()
        await tab('GUIDES')
        await p.getByRole('combobox', { name: 'Focus' }).selectOption('JUPITER')
        if (!(await expand.isVisible())) await button('Collapse controls').click()
        await expand.waitFor()
        await ready(width >= 512)
        write('viewer/' + name + '.png', await p.screenshot())
        await expand.click()
        await tab('SYSTEM')
        await button(/Create snapshot URL/).click()
        const url = (await p.locator('.advancedSnapshotUrlValue').innerText()).trim()
        pageLog.push({
          name,
          link: new URL(url).pathname,
          doc: JSON.parse(inflateRawSync(Buffer.from(url.split('/').pop(), 'base64url'))),
        })
        record()
      }
    }
    if (errors.length) throw Error('Browser reported errors')
  } finally {
    console.log('errors', errors.slice(0, 4))
    record()
    await browser.close()
  }
})().catch((e) => {
  console.error(e)
  process.exit(1)
})
