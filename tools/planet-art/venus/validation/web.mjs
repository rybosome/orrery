import { films } from './films.mjs'
import { chromium } from '@playwright/test'
import { readFileSync as read, writeFileSync as write, mkdirSync } from 'node:fs'
import { createHash } from 'node:crypto'
import assert from 'node:assert/strict'
import { join } from 'node:path'
const [url, benchmark, register, out, task = 'first'] = process.argv.slice(2)
const readJSON = (p) => JSON.parse(read(p, 'utf8'))
const digest = (bytes) => createHash('sha256').update(bytes).digest('hex')
const approved = readJSON(join(benchmark, 'stills/stations.json'))
const stations = readJSON(register).stations
const et = 535760153.36768335
mkdirSync(out)
const browser = await chromium.launch({
  headless: true,
  args: ['--use-angle=' + (process.env.ANGLE || 'metal'), '--disable-dev-shm-usage'],
})
const p = await browser.newPage({ viewport: { width: 800, height: 800 }, deviceScaleFactor: 1 })
const report = { version: browser.version(), url, errors: [], hashes: {}, frames: {} }
p.on('pageerror', (e) => {
  report.errors.push(e.message)
  console.error(e)
})
p.on('console', (m) => {
  if (m.type() === 'error' || m.text().includes('Shader Error')) {
    console.error(m.text())
    report.errors.push(m.text())
  }
})
const checks = []
p.on('response', (r) => {
  const path = new URL(r.url()).pathname
  const flat = process.env.VENUS_FLAT
  const control = flat && { '/maps/albedo': 'weather.png', '/maps/optics': 'optics.png' }[path]
  if (control || path.startsWith('/static/textures/planets/venus/'))
    checks.push(
      (async () => {
        const a = digest(await r.body())
        assert.equal(a, digest(read(control ? join(flat, control) : 'public' + path)))
        report.hashes[path] = a
      })(),
    )
})
const degrees = (x) => (x * 180) / Math.PI
function view(s, extra = {}) {
  const [width, height] = s.canvas || [800, 800]
  const [x, y] = s.offsetRxy || [0, 0]
  const distance = s.rangeKm / 6121.8
  return {
    width,
    height,
    params: {
      longitude: s.lon,
      latitude: s.lat,
      roll: -s.roll,
      distance,
      fov: 2 * degrees(Math.atan(height / (s.diameter * Math.sqrt(distance * distance - 1)))),
      offsetX: (s.diameter * x) / 2,
      offsetY: (-s.diameter * y) / 2,
      etSec: s.etSec ?? et,
      sunLongitude: degrees(Math.atan2(s.sun[1], s.sun[0])),
      sunLatitude: degrees(Math.asin(s.sun[2])),
      sunDistanceKm: s.sunDistanceKm,
      display: 'shipped',
      layer: 'all',
      circulation: 'shear',
      ...extra,
    },
  }
}
async function capture(name, s, extra = {}) {
  const { width, height, params } = view(s, extra)
  if (p.viewportSize().width !== width || p.viewportSize().height !== height) {
    await p.setViewportSize({ width, height })
    await p.waitForFunction(
      ([w, h]) => {
        const c = document.querySelector('canvas')
        return c.width === w && c.height === h
      },
      [width, height],
    )
  }
  const { info, data } = await p.evaluate((params) => {
    const info = window.planetPreview.setView(params)
    const c = document.querySelector('canvas')
    return { info, data: c.toDataURL().split(',')[1] }
  }, params)
  assert(Math.abs(info.position.reduce((t, x, i) => t + x * s.eye[i], 0) / (info.radius * info.distance) - 1) < 1e-9)
  assert(Math.abs(info.light.reduce((t, x, i) => t + x * s.sun[i], 0) - 1) < 1e-9)
  const bytes = Buffer.from(data, 'base64')
  report.frames[name] = { info, sha256: digest(bytes) }
  write(join(out, name + '.png'), bytes)
}
try {
  await p.goto(url + '?view=registered')
  await p.waitForFunction(() => ['ready', 'error'].includes(document.body.dataset.state))
  assert.equal(await p.locator('body').getAttribute('data-state'), 'ready', await p.locator('#error').textContent())
  await Promise.all(checks)
  assert.equal(Object.keys(report.hashes).length, 2)
  report.device = await p.evaluate(() => {
    const gl = document.querySelector('canvas').getContext('webgl2')
    return gl.getParameter(gl.getExtension('WEBGL_debug_renderer_info').UNMASKED_RENDERER_WEBGL)
  })
  console.log(report.device, report.hashes)
  if (task === 'edge') {
    const distance = 24500 / 6121.8,
      r = 6121.8 / 4.15853686
    const params = {
      ...view(approved.portrait).params,
      sunLongitude: undefined,
      sunLatitude: undefined,
      phase: 35.34166723,
      distance,
      fov: 2 * degrees(Math.atan(800 / (2 * r * Math.sqrt(distance * distance - 1)))),
      offsetX: r,
      display: 'calibrated',
    }
    report.edge = await p.evaluate((s) => {
      const v = window.planetPreview
      v.setView(s)
      return v.measureVenus()
    }, params)
    assert(report.edge.flux[1] > 0)
  } else if (task === 'films' || task === 'pole' || task === 'minute') {
    await films(p, view, benchmark, out, task)
  } else if (task === 'photometry') {
    report.samples = []
    const cases = [0, 10, 20, 40, 65, 90, 110, 120, 135, 145, 155, 160, 163.7, 165, 170, 175, 177, 179, 180].map(
      (phase) => [phase, 395],
    )
    cases.push(
      [26.2291653489145, 10.829153338887256],
      [131.23128738997482, 10.90073694501617],
      [128.83318038113512, 16.42210744878957],
      [127.59752703935081, 21.888828494887125],
    )
    for (const [phase, distance] of cases) {
      const params = {
        ...view(approved.portrait).params,
        sunLongitude: undefined,
        sunLatitude: undefined,
        phase,
        distance,
        fov: 2 * degrees(Math.atan(800 / (704 * Math.sqrt(distance * distance - 1)))),
        display: 'calibrated',
      }
      const result = await p.evaluate((s) => {
        const v = window.planetPreview
        v.setView(s)
        return v.measureVenus()
      }, params)
      assert(result.flux[1] > 0)
      const ratio = result.flux[1] / (report.samples[0]?.flux[1] ?? result.flux[1])
      report.samples.push({ phase, distance, ratio, ...result })
      console.log(phase, ratio.toFixed(5), result.maxGreen.toFixed(3))
    }
  } else if (task === 'first') {
    for (const key of ['near', 'glance', 'fold', 'quarter', 'thin']) await capture(key, approved[key])
    for (const key of ['focus-j2000', 'tilted', 'north', 'hairline', 'backlit'])
      await capture('sol-' + key, stations[key])
  } else {
    for (const [key, s] of Object.entries(approved)) await capture(key, s)
    for (const [key, s] of Object.entries(stations)) await capture('sol-' + key, s)
    for (const layer of [
      'all',
      'deep',
      'upper',
      'haze',
      'clear',
      'intrinsic',
      'coverage',
      'opticalDepth',
      'direct',
      'indirect',
      'transmission',
      'ringShadow',
    ])
      await capture('layer-' + layer, approved.near, { layer, display: 'calibrated' })
    for (const h of [6, 1, 0, -1, 1, 1000000, -1000000, 6, 0]) {
      const name = 'time-' + h,
        prior = report.frames[name]
      await capture(name, approved.near, { etSec: et + h * 3600 })
      if (prior) assert.equal(report.frames[name].sha256, prior.sha256)
    }
    await capture('frozen', approved.near, { etSec: 0, circulation: 'frozen' })
    assert.equal(report.frames.frozen.sha256, report.frames.near.sha256)
    await capture('rigid', approved.near, { etSec: et + 21600, circulation: 'rigid' })
  }
  assert.deepEqual(report.errors, [])
  console.log(Object.keys(report.frames).length, 'registered previews')
} finally {
  write(join(out, 'web.json'), JSON.stringify(report, null, 2) + '\n')
  await browser.close()
}
