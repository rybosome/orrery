#!/usr/bin/env node
// Exercise the real Vite production output on 127.0.0.1. The source snapshot
// stays read-only. Use the integrated scene and test alternate texture sizes
// in a disposable copy. Leave the renderer, SPICE and camera untouched.
import { createRequire } from 'node:module'
import { execFile } from 'node:child_process'
import { promisify, parseArgs } from 'node:util'
import { existsSync, createReadStream } from 'node:fs'
import { cp, copyFile, mkdir, mkdtemp, readFile, rm, symlink, writeFile } from 'node:fs/promises'
import { join, resolve, extname } from 'node:path'
import { createServer } from 'node:http'
import { inflateRawSync } from 'node:zlib'
import assert from 'node:assert/strict'
import { asJson, channels, checkMips, defaultRepo, info, save, sha } from './scene-mips.mjs'
import { watchGraphics, readPose } from './scene-probe.mjs'

const str = { type: 'string' }
const { values } = parseArgs({
  options: {
    maps: str,
    out: str,
    repo: str,
    'normal-scale': str,
    'offset-deg': str,
    width: str,
    height: str,
    tint: str,
    help: { type: 'boolean' },
  },
})
if (values.help || !values.maps || !values.out) {
  console.log(`node src/scene-check.mjs --maps DIR --out NEW_DIR [--repo DIR]
  [--offset-deg 43.876] [--normal-scale 1.6] [--tint c6e2ff] [--width 1280] [--height 900]
Use a fresh output directory. The repo defaults to ORRERY or the containing checkout.
Offset, normal scale and tint are expected values checked against the live renderer.
Exit 2 means one or more maps failed the real startup generator. See mips.json.
No changes to an Orrery checkout. Run local automated Chromium with loopback access.`)
  process.exit(values.help ? 0 : 1)
}
const repo = resolve(values.repo ?? defaultRepo)
const out = resolve(values.out),
  maps = resolve(values.maps)
const local = createRequire(join(repo, 'package.json'))
const { chromium } = local('@playwright/test')
const { PNG } = local('pngjs')
const offset = Number(values['offset-deg'] ?? 43.876)
const focus = Number((offset - 90).toFixed(9))
const normalScale = Number(values['normal-scale'] ?? 1.6)
const tint = '#' + (values.tint ?? 'c6e2ff').replace(/^#/, '').toLowerCase()
assert.match(tint, /^#[a-f0-9]{6}$/)
const viewport = { width: Number(values.width ?? 1280), height: Number(values.height ?? 900) }
assert(normalScale >= 0 && normalScale <= 10 && Math.abs(focus) <= 180)
assert(viewport.width >= viewport.height && viewport.height >= 600)
await mkdir(out, { recursive: true })
const mips = await checkMips(repo, maps, out)
if (!mips.ok) process.exit(2)
const width = mips.width
const report = {
  node: process.version,
  viewport,
  width,
  offsetDeg: offset,
  focusDeg: focus,
  normalScale,
  tint,
  source: {},
  textureBytes: mips.transferBytes,
  mipBytes: mips.startupBytes,
  build: {},
  browser: {},
  tests: {},
  comparisons: {},
}
const run = promisify(execFile)
const scratch = await mkdtemp(join(out, '.scene-build-'))
const dist = join(scratch, 'dist')
const closeTo = (actual, expected, tol, label) =>
  assert(Math.abs(actual - expected) < tol, `${label}: ${actual}, expected ${expected} ±${tol}`)

async function build() {
  // Use the same WASM prebuild step and Vite plugins as the production package.
  // Attribution is checked separately by the checkout's assets:check command.
  const resources = [
    'src',
    'public',
    'custom-kernels',
    'scripts',
    'package.json',
    'index.html',
    'vite.config.ts',
    'tsconfig.json',
    'tsconfig.app.json',
    'tsconfig.node.json',
    'tsconfig.typecheck.json',
  ]
  await Promise.all(resources.map((f) => cp(join(repo, f), join(scratch, f), { recursive: true })))
  await symlink(join(repo, 'node_modules'), join(scratch, 'node_modules'), 'dir')
  const code = [
    'src/scenes/trappist1.ts',
    'src/scene/BodyMesh.ts',
    'src/renderer/createThreeRuntime.ts',
    'src/renderer/createStarPostprocessing.ts',
    'src/scene/runtime/focusAutoZoom.ts',
    'src/scene/runtime/initSpiceSceneRuntime.ts',
    'src/scene/loadTextureCached.ts',
    'src/controls/physicalScale.ts',
    'src/runtimeConfig/sceneCanvasRuntimeConfig.ts',
    'src/SceneCanvas.tsx',
    'scripts/planet-mips.mjs',
    'vite.config.ts',
    'custom-kernels/trappist-1/pack.json',
    'custom-kernels/trappist-1/model/model.json',
  ]
  report.source = Object.fromEntries(
    await Promise.all(code.map(async (f) => [f, (await info(join(scratch, f))).sha256])),
  )
  const path = join(scratch, code[0])
  const input = await readFile(path, 'utf8')
  // The shipping 4K build uses the original source verbatim. For an
  // alternate size, change only d's URL suffixes in the disposable copy.
  let text = input
  if (width !== 4096) {
    assert.equal(input.split('-4k.').length, 4, 'Review the three rockySurface texture URLs')
    text = input.replaceAll('-4k.', "-${planet === 'd' ? '" + width / 1024 + "k' : '4k'}.")
    await writeFile(path, text)
  }
  report.build.textureWidthOverride = width !== 4096
  report.build.sceneSha256 = sha(text)
  await save(join(out, 'scene-trappist1.ts.txt'), text)
  await Promise.all(
    channels.map((f) => copyFile(join(maps, f), join(scratch, 'public/static/textures/planets', mips.files[f].name))),
  )
  for (const [name, args] of [
    ['sync', ['scripts/sync-tspice-backend-wasm-assets.mjs']],
    ['vite', ['node_modules/vite/bin/vite.js', 'build', '--configLoader', 'runner']],
  ]) {
    try {
      const { stdout, stderr } = await run(process.execPath, args, { cwd: scratch, maxBuffer: 8 * 1024 * 1024 })
      await save(join(out, name + '.log'), stdout + stderr)
    } catch (e) {
      await save(join(out, name + '.log'), (e.stdout ?? '') + (e.stderr ?? ''))
      throw e
    }
  }
  report.build.assets = {}
  for (const file of Object.values(mips.files)) {
    const paths = [['static/textures/planets/' + file.name, file]]
    if (file.usesMip) paths.push(['static/mips/' + file.name + '.png', file.mip])
    for (const [path, expected] of paths) {
      const asset = await info(join(dist, path))
      assert.equal(asset.sha256, expected.sha256, path)
      report.build.assets['/' + path] = asset
    }
  }
  console.log('Vite build passed. Source and mip hashes agree.')
}

async function serve() {
  const types = {
    '.js': 'text/javascript',
    '.mjs': 'text/javascript',
    '.html': 'text/html',
    '.png': 'image/png',
    '.jpg': 'image/jpeg',
    '.css': 'text/css',
    '.svg': 'image/svg+xml',
    '.wasm': 'application/wasm',
    '.json': 'application/json',
    '.ico': 'image/x-icon',
  }
  const server = createServer((req, res) => {
    const path = new URL(req.url, 'http://127.0.0.1').pathname
    const file = join(dist, /^\/trappist-1(\/s\/[\w-]+)?\/?$/.test(path) ? 'index.html' : path)
    if (!file.startsWith(dist + '/') || !existsSync(file)) {
      res.writeHead(404)
      res.end('Missing')
      return
    }
    const stream = createReadStream(file)
    res.setHeader('Content-Type', types[extname(file)] ?? 'application/octet-stream')
    res.setHeader('Cache-Control', 'no-store')
    stream.on('error', () => {
      res.writeHead(404)
      res.end()
    })
    stream.pipe(res)
  })
  await new Promise((accept, reject) => server.once('error', reject).listen(0, '127.0.0.1', accept))
  return server
}

const frame = async (page) =>
  page.evaluate(() => new Promise((resolve) => requestAnimationFrame(() => requestAnimationFrame(() => resolve()))))
const expand = (page) => page.getByRole('button', { name: 'Expand controls' })
const collapse = (page) => page.getByRole('button', { name: 'Collapse controls' })
const focusUI = (page) => page.getByRole('combobox', { name: 'Focus' })
const tab = async (page, name) => page.getByRole('tab', { name, exact: true }).click()
async function screenshot(page, name) {
  await frame(page)
  await page.screenshot({ path: join(out, name + '.png') })
  console.log(name)
}

async function share(page) {
  await tab(page, 'SYSTEM')
  await page.getByRole('button', { name: /Create snapshot URL/ }).click()
  const url = new URL(await page.locator('.advancedSnapshotUrlValue').innerText())
  const path = url.pathname
  assert.match(path, /^\/trappist-1\/s\/[\w-]+$/)
  const document = JSON.parse(inflateRawSync(Buffer.from(path.split('/').pop(), 'base64url')))
  assert.equal(document.focusBodyId, 'd')
  assert.equal(document.v, 2)
  assert.equal(document.sceneId, 'trappist-1')
  assert.equal(document.camera.orbitUp, 'y')
  assert.equal(document.player.playing, false)
  assert.equal(document.scale.planetScaleMultiplier, 1)
  assert.equal(document.scale.cameraFovDeg, 50)
  closeTo(
    document.camera.radius,
    0.005026 * Math.hypot(1, 1 / (0.8 * Math.tan((Math.PI * 25) / 180))),
    1e-8,
    'camera radius',
  )
  return { path, document }
}

function deferred() {
  let release
  const promise = new Promise((resolve) => (release = resolve))
  return { release, promise }
}
async function visit(browser, base, name, restore) {
  const held = name === 'restore',
    noPost = name === 'off'
  const record = (report.tests[name] = { logs: [], errors: [], assets: [] })
  const context = await browser.newContext({ viewport, deviceScaleFactor: 1, reducedMotion: 'no-preference' })
  const page = await context.newPage()
  await page.addInitScript(watchGraphics)
  page.setDefaultTimeout(60000)
  page.on('console', (m) => {
    if (m.type() === 'warning' || m.type() === 'error') record.logs.push(m.text())
    if (m.type() === 'error' || /CONTEXT_LOST|INVALID_VALUE|OUT_OF_MEMORY|Failed to load body/.test(m.text()))
      record.errors.push(m.text())
  })
  page.on('pageerror', (err) => record.errors.push(err.message))
  page.on('response', (res) => {
    const f = new URL(res.url()).pathname
    if (!res.ok()) record.errors.push(res.status() + ' ' + f)
    if (
      f.includes('trappist-1d-') ||
      f.includes('/static/immutable/') ||
      f.includes('trappist-1b-') ||
      f.includes('trappist-1c-')
    )
      record.assets.push(f)
  })
  const gates = Object.fromEntries(channels.map((f) => [mips.files[f].name, deferred()]))
  await page.route('**/*', async (route) => {
    const url = new URL(route.request().url())
    if (url.origin !== base) {
      await route.abort()
      return
    }
    const gate = gates[url.pathname.split('/').pop()]
    if (held && gate && url.pathname.startsWith('/static/textures/planets/')) await gate.promise
    await route.continue().catch(() => {})
  })
  const release = () => Object.values(gates).forEach((g) => g.release())
  const measure = async () => page.evaluate(() => window.__cleftReview)
  const ready = async () => {
    await page.waitForFunction(
      () =>
        window.__cleftReview?.last?.normalScale && document.querySelector('canvas.sceneCanvas')?.style.filter === '',
    )
  }
  const allFine = async () => {
    await page.waitForFunction(
      () =>
        window.__cleftReview.last &&
        ['detail_map', 'detail_normalMap', 'detail_roughnessMap'].every(
          (key) => (window.__cleftReview.last[key] ?? 1) === 1,
        ),
    )
  }
  try {
    const path = restore?.path ?? '/trappist-1'
    await page.goto(base + path + (noPost ? '?e2e=1&sunPostprocessMode=off' : ''), { waitUntil: 'domcontentloaded' })
    assert.equal(await page.title(), 'Orrery | TRAPPIST-1')
    if (!noPost) await expand(page).waitFor()
    if (!restore) {
      await page.waitForFunction(() => document.querySelector('canvas.sceneCanvas')?.style.filter === '')
      await screenshot(page, 'boot')
      await expand(page).click()
      await tab(page, 'GUIDES')
      assert.equal(await focusUI(page).inputValue(), 'b')
      await focusUI(page).selectOption('d')
      await page.getByRole('button', { name: 'Surface', exact: true }).waitFor()
      await collapse(page).click()
      await page.mouse.move(4, 4)
      await ready()
      await allFine()
      await screenshot(page, 'focus')
    } else if (held) {
      await ready()
      const low = await measure()
      assert.deepEqual(low.alphas.at(-1).blend, [0, 0, 0])
      await screenshot(page, 'startup')
      gates[mips.files['albedo.jpg'].name].release()
      await page.waitForFunction(() => window.__cleftReview.last.detail_map === 1)
      assert.deepEqual((await measure()).alphas.at(-1).blend, [1, 0, 0])
      await screenshot(page, 'albedo')
      release()
      await allFine()
      await screenshot(page, 'restored')
    } else {
      await ready()
      if (!noPost) await allFine()
      await screenshot(page, noPost ? 'no-post' : 'unthrottled')
    }
    record.graphics = await measure()
    record.pose = readPose(record.graphics)
    const pose = record.pose
    console.log(name, 'focus, stellar longitude and phase', pose.focusLonDeg, pose.substellarLonDeg, pose.phaseDeg)
    closeTo(pose.focusLonDeg, focus, 0.0001, 'camera body longitude')
    closeTo(pose.focusLatDeg, 0, 0.0001, 'camera latitude')
    closeTo(pose.substellarLonDeg, -2.124, 0.01, 'SPICE solar longitude at initial ET')
    closeTo(pose.northUp, 1, 0.0001, 'north direction')
    closeTo(pose.fractionOfHeight, 0.8, 0.0001, 'projected diameter')
    closeTo(pose.fovDeg, 50, 0.0001, 'field of view')
    assert(pose.lightRight)
    assert(
      record.graphics.geometries.some((lon) => Math.abs(lon - focus) < 0.0001),
      'Body longitude of atlas −90° meridian',
    )
    const uniforms = record.graphics.last
    closeTo(uniforms.normalScale[0], normalScale, 0.0001, 'normal scale')
    closeTo(uniforms.uNightAlbedo, 0.04, 0.0001, 'night albedo')
    closeTo(uniforms.uTerminatorTwilight, 0.12, 0.0001, 'twilight')
    for (let i = 0; i < 3; i++) {
      const srgb = parseInt(tint.slice(1 + 2 * i, 3 + 2 * i), 16) / 255
      const linear = srgb <= 0.04045 ? srgb / 12.92 : ((srgb + 0.055) / 1.055) ** 2.4
      closeTo(uniforms.diffuse[i], linear, 0.0001, 'linear tint')
    }
    if (!noPost) {
      assert.equal(record.graphics.post.toneMapMode, 2)
      assert.equal(record.graphics.post.exposure, 1.5)
    } else assert.equal(record.graphics.post.toneMapMode, undefined)
    const expectedURLs = Object.keys(report.build.assets).filter(
      (f) => held || (!noPost && restore) || !f.startsWith('/static/mips/'),
    )
    for (const url of expectedURLs) {
      assert(record.assets.includes(url), 'Missing response ' + url)
      const tex = record.graphics.textures.find((t) => t.url === url)
      assert.equal(tex?.width, url.includes('/mips/') ? 192 : width, 'WebGL upload ' + url)
    }
    if (noPost) return
    await expand(page).click()
    await tab(page, 'GUIDES')
    assert.equal(await focusUI(page).inputValue(), 'd')
    assert.equal(await page.getByText('Invalid shared snapshot URL', { exact: false }).count(), 0)
    const captured = await share(page)
    record.snapshot = captured.document
    if (restore) {
      assert.deepEqual(captured.document.camera, restore.document.camera)
      assert.equal(captured.document.player.etSec, restore.document.player.etSec)
      assert.deepEqual(captured.document.rendering, restore.document.rendering)
    } else await save(join(out, 'share-path.txt'), captured.path + '\n')
    assert.equal(record.errors.length, 0, record.errors.join('\n'))
    return captured
  } catch (error) {
    record.error = error.message
    record.graphics = await measure().catch(() => undefined)
    await page.screenshot({ path: join(out, name + '-failure.png'), timeout: 5000 }).catch(() => {})
    throw error
  } finally {
    release()
    await context.close()
  }
}

async function compare(before, after) {
  const [a, b] = await Promise.all(
    [before, after].map(async (name) => PNG.sync.read(await readFile(join(out, name + '.png')))),
  )
  const { width: w, height: h } = a
  assert.equal(w, b.width)
  assert.equal(h, b.height)
  const maskRadius = 0.37 * h
  const error = [0, 0, 0],
    rms = [0, 0, 0],
    delta = [0, 0, 0]
  let pixels = 0
  for (let y = 0; y < h; y++)
    for (let x = 0; x < w; x++) {
      if ((x + 0.5 - w / 2) ** 2 + (y + 0.5 - h / 2) ** 2 > maskRadius ** 2) continue
      pixels++
      for (let k = 0; k < 3; k++) {
        const idx = (x + y * w) * 4 + k,
          diff = b.data[idx] - a.data[idx]
        error[k] += Math.abs(diff)
        rms[k] += diff * diff
        delta[k] += diff
      }
    }
  const stats = {
    maskRadius,
    pixels,
    mae: error.map((v) => v / pixels),
    rms: rms.map((v) => Math.sqrt(v / pixels)),
    meanShift: delta.map((v) => v / pixels),
  }
  report.comparisons[before + '-to-' + after] = stats
  return stats
}

try {
  await build()
  const server = await serve()
  let browser
  try {
    const base = 'http://127.0.0.1:' + server.address().port
    browser = await chromium.launch({ args: ['--use-angle=swiftshader', '--enable-unsafe-swiftshader'] })
    report.browser = { chromium: browser.version(), graphics: 'SwiftShader', viewport }
    const share = await visit(browser, base, 'first')
    await visit(browser, base, 'restore', share)
    await visit(browser, base, 'natural', share)
    await visit(browser, base, 'off', share)
    const diff = await compare('focus', 'restored')
    await Promise.all([
      compare('startup', 'restored'),
      compare('albedo', 'restored'),
      compare('restored', 'unthrottled'),
      compare('no-post', 'restored'),
    ])
    assert(Math.max(...diff.mae) < 1, 'Restored focus differs from original')
    for (const test of Object.values(report.tests)) assert.deepEqual(test.errors, [])
    report.ok = true
    console.log('Scene verification passed at', width)
  } finally {
    await browser?.close()
    server.closeAllConnections()
    server.close()
  }
} catch (e) {
  report.ok = false
  report.error = e.message
  console.error(e)
  process.exitCode = 1
} finally {
  await save(join(out, 'scene.json'), asJson(report))
  await rm(scratch, { recursive: true, force: true })
}
