/* global process, URL, window, navigator, document, Buffer, performance, console, structuredClone */
// Exercise the production build, using the same camera checks as e.
import { join } from 'node:path'
import { chromium } from '@playwright/test'
import { mip } from '../../../../scripts/planet-mips.mjs'
import { files, color, normalScale } from './maps.mjs'
import { mkdir, readFile, readdir, writeFile } from 'node:fs/promises'
import { createHash } from 'node:crypto'
import { deflateRawSync } from 'node:zlib'
import assert from 'node:assert/strict'
import { watchGraphics, readPose } from './probe.mjs'
import stations from '../blend/views.json' with { type: 'json' }
import {
  serve,
  screenshot,
  frame,
  out,
  dist,
  expand,
  tab,
  focusUI,
  collapse,
  closeTo,
  report,
  share,
  deferred,
  compare,
  PNG,
} from '../../trappist-1e/viewer/handlers.mjs'
const hash = (b) => createHash('sha256').update(b).digest('hex')
const prefix = 'trappist-1h-',
  metal = process.env.BACKEND === 'metal'
const views = Object.values(files)
const viewport = { width: 1280, height: 900 }
const regional = {
  close: [stations.glints, 1.48],
  region: [stations.region, 1.176],
  approach: [stations.approach, 1.12],
}
await mkdir(out, { recursive: true })
report.source = {}
report.assets = {}
report.tests = {}
report.viewport = viewport
for (const file of [
  'vite.config.ts',
  'scripts/planet-mips.mjs',
  'src/scenes/trappist1.ts',
  'src/scene/BodyMesh.ts',
  'src/scene/runtime/initSpiceSceneRuntime.ts',
  'src/renderer/createStarPostprocessing.ts',
])
  report.source[file] = hash(await readFile(file))
const textures = 'static/textures/planets/'
assert.equal((await readdir(join(dist, textures))).filter((s) => s.startsWith(prefix)).length, 3)
for (const f of views) {
  const b = await readFile(join(dist, textures + f.name)),
    m = await readFile(join(dist, 'static/mips/' + f.name + '.png'))
  assert.equal(hash(b), f.sha256)
  assert.equal(hash(await readFile(f.path)), f.sha256)
  const format = f === files.albedo ? 'srgb' : ['linear', 'linear', 'linear']
  assert.equal(hash(m), hash(mip(textures + f.name, { width: 512, format })))
  const { width, height } = PNG.sync.read(m)
  assert.equal(width, 512)
  assert.equal(height, 256)
  report.assets[f.name] = {
    bytes: b.length,
    sha256: f.sha256,
    mip: { bytes: m.length, width, height, sha256: hash(m) },
  }
}
const preview = process.env.ORRERY_PREVIEW && new URL(process.env.ORRERY_PREVIEW)
if (preview) assert.equal(preview.protocol, 'https:')
const guide = await readFile('custom-kernels/trappist-1/README.md', 'utf8')
const link = guide.match(/^\[missing-rim\]: (\S+)/m)
assert(link, 'Missing [missing-rim] link in system guide')
const documentedPath = new URL(link[1]).pathname
assert.match(documentedPath, /^\/trappist-1\/s\/[\w-]+$/)
const srv = preview ? null : await serve()
const base = preview ? preview.origin : 'http://127.0.0.1:' + srv.address().port
report.target = base
let browser
const screenshotNeutral = async (page, name) => {
  await page.mouse.move(4, 4)
  await screenshot(page, name)
}
async function visit(name, restore) {
  const held = name === 'staged',
    off = name === 'no-post',
    local = regional[name],
    failed = name === 'fallback'
  const ctx = await browser.newContext({ viewport, deviceScaleFactor: 1, reducedMotion: 'no-preference' })
  const page = await ctx.newPage()
  const record = (report.tests[name] = { requests: [], errors: [], warnings: [] })
  const gates = Object.fromEntries(views.map((f) => [f.name, deferred()]))
  const release = () => Object.values(gates).forEach((g) => g.release())
  const measure = () => page.evaluate(() => window.__hReview)
  await page.addInitScript(watchGraphics, held)
  if (name === 'limited') await page.addInitScript(() => Object.defineProperty(navigator, 'deviceMemory', { value: 2 }))
  page.setDefaultTimeout(45000)
  page.on('pageerror', (e) => record.errors.push(e.message))
  page.on('console', (m) => {
    const a = m.text()
    if (m.type() === 'warning') record.warnings.push(a)
    if (
      (m.type() === 'error' && !(failed && a.includes('ERR_FAILED'))) ||
      /CONTEXT_LOST|INVALID_VALUE|OUT_OF_MEMORY|Failed to load body/.test(a)
    )
      record.errors.push(a)
  })
  page.on('response', (r) => {
    const u = new URL(r.url()).pathname
    if (!r.ok()) record.errors.push(r.status() + ' ' + u)
    if (u.includes(prefix) || u.includes('/static/immutable/')) record.requests.push(u)
  })
  await page.route('**/*', async (route) => {
    const u = new URL(route.request().url())
    if (u.origin !== base) return route.abort()
    const key = u.pathname.split('/').at(-1)
    if (failed && key === files.normal.name) return route.abort()
    if (held && gates[key]) await gates[key].promise
    await route.continue().catch(() => {})
  })
  const ready = () =>
    page.waitForFunction(
      () => window.__hReview?.last?.normalScale && document.querySelector('canvas.sceneCanvas')?.style.filter === '',
    )
  const finished = () =>
    page.waitForFunction((fail) => {
      const v = window.__hReview?.last
      return (
        !!v &&
        ['detail_map', 'detail_normalMap', 'detail_roughnessMap'].every(
          (k) => (v[k] ?? 1) === (fail && k === 'detail_normalMap' ? 0 : 1),
        )
      )
    }, failed)
  try {
    await page.goto(base + (restore?.path ?? '/trappist-1') + (off ? '?e2e=1&sunPostprocessMode=off' : ''), {
      waitUntil: 'domcontentloaded',
    })
    await page.waitForFunction(() => document.querySelector('canvas.sceneCanvas')?.style.filter === '')
    if (!off) await expand(page).waitFor()
    if (!restore) {
      await screenshotNeutral(page, 'boot')
      await expand(page).click()
      await tab(page, 'GUIDES')
      assert.equal(await focusUI(page).inputValue(), 'b')
      record.beforeFocus = record.requests.filter((x) => x.includes(prefix))
      await focusUI(page).selectOption('h')
      await page.getByRole('button', { name: 'Surface', exact: true }).waitFor()
      await collapse(page).click()
    }
    await ready()
    if (held) {
      const startup = await measure()
      assert.deepEqual(startup.first.blend, [0, 0, 0])
      assert.deepEqual(startup.alphas.at(-1).blend, [0, 0, 0])
      const first = await page.evaluate(() => window.__firstHCanvas)
      assert(first?.startsWith('data:image/png;base64,'))
      const raw = Buffer.from(first.split(',')[1], 'base64')
      await writeFile(join(out, 'first.png'), raw)
      record.firstFrameHash = hash(raw)
      await screenshotNeutral(page, 'startup')
      gates[files.albedo.name].release()
      await page.waitForFunction(() => window.__hReview.last.detail_map === 1)
      assert.deepEqual((await measure()).alphas.at(-1).blend, [1, 0, 0])
      await screenshotNeutral(page, 'albedo')
      release()
    }
    if (!off) await finished()
    if (failed) assert.ok(record.warnings.some((s) => s.includes('Keeping preview texture')))
    await screenshotNeutral(page, held ? 'restored' : name)
    record.graphics = await measure()
    record.resources = await page.evaluate(() =>
      performance
        .getEntriesByType('resource')
        .filter((e) => e.name.includes('trappist-1h-'))
        .map((e) => ({
          url: new URL(e.name).pathname,
          atMs: e.startTime,
          endMs: e.responseEnd,
          durationMs: e.duration,
          encodedBodySize: e.encodedBodySize,
        })),
    )
    if (held || name === 'unthrottled') {
      const previous = [0, 0, 0]
      for (const { blend } of record.graphics.alphas)
        blend.forEach((x, i) => {
          assert(x >= previous[i] && x <= 1, 'Nonmonotone refinement')
          previous[i] = x
        })
      assert.deepEqual(previous, [1, 1, 1])
    }
    const pose = (record.pose = readPose(record.graphics))
    record.renderer = await page.evaluate(() => {
      const gl = document.querySelector('canvas.sceneCanvas').getContext('webgl2')
      const ext = gl.getExtension('WEBGL_debug_renderer_info')
      return ext && gl.getParameter(ext.UNMASKED_RENDERER_WEBGL)
    })
    if (metal) assert(/metal/i.test(record.renderer) && !/swiftshader/i.test(record.renderer))
    console.log(
      name,
      'longitude',
      pose.focusLonDeg,
      'latitude',
      pose.focusLatDeg,
      'star',
      pose.substellarLonDeg,
      'phase',
      pose.phaseDeg,
    )
    closeTo(pose.focusLonDeg, local ? local[0].lon : -52.32373589, 0.001, 'longitude')
    closeTo(pose.focusLatDeg, local ? local[0].lat : 0, 0.001, 'latitude')
    closeTo(pose.substellarLonDeg, -0.32373589, 0.01, 'midpoint star')
    if (local) {
      closeTo(pose.cameraKm, local[1] * 4817, 0.01, 'height above center')
      const canvas = await page.locator('canvas.sceneCanvas').boundingBox()
      record.fieldKm =
        (2 * (pose.cameraKm - pose.radiusKm) * Math.tan((pose.fovDeg * Math.PI) / 360) * canvas.width) / canvas.height
      // The production near plane is one tenth of orbital camera distance.
      assert(pose.cameraKm * 0.9 > pose.radiusKm)
    }
    if (!local) {
      closeTo(pose.phaseDeg, 52, 0.001, 'phase')
      closeTo(pose.northUp, 1, 0.001, 'north up')
      closeTo(pose.fractionOfHeight, 0.8, 0.0001, 'framing')
    }
    closeTo(pose.fovDeg, 50, 0.0001, 'scene FOV')
    assert(pose.lightRight)
    assert(record.graphics.geometries.includes(-90))
    const u = record.graphics.last
    closeTo(u.normalScale[0], normalScale, 0.0001, 'normal gain')
    closeTo(u.uNightAlbedo, 0.04, 0.0001, 'night')
    closeTo(u.uTerminatorTwilight, 0.1, 0.0001, 'twilight')
    closeTo(u.uTwilightBelowHorizon, 0.015, 0.0001, 'twilight edge')
    for (let i = 0; i < 3; i++) {
      const v = parseInt(color.slice(2 * i, 2 * i + 2), 16) / 255
      closeTo(u.diffuse[i], v <= 0.04045 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4, 0.0001, 'tint')
    }
    if (off) assert.equal(record.graphics.post.toneMapMode, undefined)
    else {
      assert.equal(record.graphics.post.toneMapMode, 2)
      assert.equal(record.graphics.post.exposure, 1.5)
    }
    for (const f of views) {
      const tex = record.graphics.textures.find((t) => t.url.endsWith('/' + f.name))
      if (held) assert.equal(record.graphics.textures.find((t) => t.url.endsWith('/' + f.name + '.png'))?.width, 512)
      if (failed && f === files.normal) assert.equal(tex, undefined)
      else if (!off) {
        assert(tex, 'Full texture absent ' + f.name)
        assert.equal(tex.width, f.width)
        assert.equal(tex.width, 2 * tex.height)
      }
    }
    assert.deepEqual(record.errors, [])
    if (name === 'limited') {
      record.reportedGB = await page.evaluate(() => navigator.deviceMemory)
      assert.equal(record.reportedGB, 2)
    }
    if (off || local || failed || name === 'limited') return
    await expand(page).click()
    await tab(page, 'GUIDES')
    assert.equal(await focusUI(page).inputValue(), 'h')
    if (held) {
      const inspect = page.getByRole('button', { name: 'Inspect', exact: true })
      await inspect.click()
      const panel = page.getByRole('complementary', { name: 'TRAPPIST-1 h' })
      await panel.getByRole('button', { name: 'Show advanced info' }).click()
      assert.equal(await panel.locator('.selectionArtworkLabel').innerText(), 'Imagined surface')
      await panel.getByRole('button', { name: /Field guide/ }).click()
      const guide = page.getByRole('dialog', { name: /TRAPPIST-1/ })
      const description = guide.locator('.researchInterpretation')
      record.interpretation = await description.innerText()
      assert.match(record.interpretation, /The Missing Rim/)
      assert.match(await guide.getByRole('link', { name: /Transit times/ }).getAttribute('href'), /#L434-L447$/)
      await description.scrollIntoViewIfNeeded()
      await screenshotNeutral(page, 'inspector')
      await guide.getByRole('button', { name: 'Close system survey' }).click()
      await inspect.click()
    }
    const item = await share(page, 'h', 4817)
    record.snapshot = item.document
    if (restore) {
      assert.deepEqual(item.document.camera, restore.document.camera)
      assert.equal(item.document.player.etSec, restore.document.player.etSec)
    } else {
      await writeFile(join(out, 'share-path.txt'), item.path + '\n')
      await tab(page, 'TIME')
      const label = page.locator('.playbackTimeValue').last()
      const before = await label.innerText()
      await page.getByTitle('Play', { exact: true }).click()
      await page.waitForFunction(
        (before) => Array.from(document.querySelectorAll('.playbackTimeValue')).at(-1).innerText !== before,
        before,
      )
      await page.getByTitle('Pause', { exact: true }).click()
      const after = await label.innerText()
      assert.notEqual(before, after)
      await frame(page)
      record.playback = { before, after, pose: readPose(await measure()) }
      await tab(page, 'SCALE')
      await page.getByTitle('Solar scale preset').click()
      await collapse(page).click()
      await screenshotNeutral(page, 'system')
    }
    assert.deepEqual(record.errors, [])
    return item
  } catch (e) {
    record.problem = e.message
    record.graphics = await measure().catch(() => null)
    await page.screenshot({ path: join(out, name + '-error.png'), timeout: 4000 }).catch(() => {})
    throw e
  } finally {
    release()
    await ctx.close()
  }
}
try {
  browser = await chromium.launch({
    args: metal
      ? ['--enable-gpu', '--use-angle=metal', '--disable-software-rasterizer']
      : ['--use-angle=swiftshader', '--enable-unsafe-swiftshader'],
  })
  report.chromium = browser.version()
  const item = await visit('focus')
  await visit('staged', { ...item, path: documentedPath })
  assert(Math.max(...(await compare('focus', 'restored')).mae) < 1)
  await compare('startup', 'restored')
  await compare('albedo', 'restored')
  if (process.argv[3] !== 'quick') {
    await visit('unthrottled', item)
    await compare('restored', 'unthrottled')
    await visit('limited', item)
    await compare('limited', 'restored')
    await visit('fallback', item)
    await compare('fallback', 'restored')
    await visit('no-post', item)
    await compare('no-post', 'restored')
    for (const [name, [region, distance]] of Object.entries(regional)) {
      const doc = structuredClone(item.document)
      doc.camera.yaw += ((52.32373589 + region.lon) * Math.PI) / 180
      doc.camera.pitch = (region.lat * Math.PI) / 180
      doc.camera.radius = 0.004817 * distance
      const path =
        '/trappist-1/s/' + deflateRawSync(Buffer.from(JSON.stringify(doc)), { level: 9 }).toString('base64url')
      await writeFile(join(out, name + '-path.txt'), path + '\n')
      await visit(name, { path })
    }
  }
} finally {
  await browser?.close()
  srv?.close()
  await writeFile(join(out, 'scene.json'), JSON.stringify(report, null, 2) + '\n')
}
