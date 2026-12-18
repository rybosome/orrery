// Run from the repository root after pnpm run build. Write captures outside the checkout.
import {
  compare,
  serve,
  report,
  expand,
  collapse,
  focusUI,
  tab,
  screenshot,
  share,
  deferred,
  out,
  dist,
  closeTo,
  PNG,
} from './handlers.mjs'
import { watchGraphics, readPose } from './probe.mjs'
import { createRequire } from 'node:module'
import { resolve, join } from 'node:path'
import { mkdir, readFile, readdir, writeFile } from 'node:fs/promises'
import { deflateRawSync, inflateRawSync } from 'node:zlib'
import { createHash } from 'node:crypto'
import assert from 'node:assert/strict'
const { chromium } = createRequire(resolve('package.json'))('@playwright/test')
const viewport = { width: 1280, height: Number(process.env.HEIGHT ?? 900) },
  prefix = 'trappist-1e-',
  full = !['quick', 'local'].includes(process.argv[3])
await mkdir(out, { recursive: true })
const hash = (x) => createHash('sha256').update(x).digest('hex')
report.assets = {}
report.tests = {}
report.viewport = viewport
report.source = {}
for (const f of [
  'src/scene/WetBody.ts',
  'src/scene/wetMaps.ts',
  'src/scene/wet.glsl',
  'src/scene/runtime/initSpiceSceneRuntime.ts',
  'src/scenes/trappist1.ts',
  'src/renderer/createStarPostprocessing.ts',
  'vite.config.ts',
  'scripts/planet-mips.mjs',
]) {
  report.source[f] = hash(await readFile(f))
}
const files = (await readdir(join(dist, 'static/textures/planets'))).filter((f) => f.startsWith(prefix))
const mandatory = files.filter((f) => !f.includes('strait-'))
assert.equal(mandatory.length, 8)
assert.equal(files.length, 14)
const mips = await readdir(join(dist, 'static/mips'))
for (const f of files) {
  const src = 'static/textures/planets/' + f,
    preview = 'static/mips/' + f + '.png'
  const bytes = await readFile(join(dist, src))
  assert.equal(hash(bytes), hash(await readFile(join('public', src))))
  report.assets[f] = { bytes: bytes.length, sha256: hash(bytes) }
  assert.equal(mips.includes(f + '.png'), mandatory.includes(f))
  if (mandatory.includes(f)) {
    const small = await readFile(join(dist, preview)),
      image = PNG.sync.read(small)
    assert.equal(image.width, 512)
    assert.equal(image.height, 256)
    report.assets[f].mip = { bytes: small.length, sha256: hash(small), width: image.width, height: image.height }
  }
}
const server = await serve()
const base = 'http://127.0.0.1:' + server.address().port
const metal = process.env.BACKEND === 'metal'
const browser = await chromium.launch({
  args: metal
    ? ['--enable-gpu', '--use-angle=metal', '--disable-software-rasterizer']
    : ['--use-angle=swiftshader', '--enable-unsafe-swiftshader'],
})
report.chromium = browser.version()
async function visit(name, restore) {
  const record = (report.tests[name] = { requests: [], errors: [], warnings: [] })
  const context = await browser.newContext({ viewport, deviceScaleFactor: 1 })
  const page = await context.newPage()
  await page.addInitScript(watchGraphics)
  page.setDefaultTimeout(75000)
  const held = name === 'staged',
    off = name === 'no-post',
    fail = name === 'failure',
    local = name === 'regional',
    low = name === 'limited'
  if (low)
    await page.addInitScript(() => {
      Object.defineProperty(navigator, 'deviceMemory', { value: 2 })
    })
  const measure = () => page.evaluate(() => window.__wetReview)
  const waitFor = (level) =>
    page.waitForFunction(
      (level) =>
        window.__wetReview?.last?.wetLevel === level &&
        document.querySelector('canvas.sceneCanvas')?.style.filter === '',
      level,
    )
  const gates = Object.fromEntries(mandatory.map((f) => [f, deferred()]))
  const release = () => Object.values(gates).forEach((g) => g.release())
  page.on('console', (m) => {
    const log = m.text()
    if (m.type() === 'warning') record.warnings.push(log)
    if ((m.type() === 'error' && !fail) || /CONTEXT_LOST|INVALID_VALUE|OUT_OF_MEMORY|WebGL.*Error/.test(log)) {
      console.log(log)
      record.errors.push(log)
    }
  })
  page.on('pageerror', (e) => record.errors.push(e.message))
  page.on('response', (r) => {
    const path = new URL(r.url()).pathname
    if (!r.ok()) record.errors.push(r.status() + ' ' + path)
    if (path.includes(prefix)) record.requests.push(path)
  })
  await page.route('**/*', async (route) => {
    const u = new URL(route.request().url())
    if (u.origin !== base) return route.abort()
    const file = u.pathname.split('/').pop()
    if (held && gates[file]) await gates[file].promise
    if (fail && file.endsWith(prefix + 'water.png')) return route.abort()
    await route.continue().catch(() => {})
  })
  try {
    await page.goto(base + (restore?.path ?? '/trappist-1') + (off ? '?e2e=1&sunPostprocessMode=off' : ''), {
      waitUntil: 'domcontentloaded',
    })
    await page.waitForFunction(() => document.querySelector('canvas.sceneCanvas')?.style.filter === '')
    if (!restore) {
      await expand(page).waitFor()
      await screenshot(page, 'boot')
      await expand(page).click()
      await tab(page, 'GUIDES')
      assert.equal(await focusUI(page).inputValue(), 'b')
      assert(!record.requests.some((f) => f.includes('/static/textures/planets/' + prefix)))
      await focusUI(page).selectOption('e')
      await page.getByRole('button', { name: 'Surface', exact: true }).waitFor()
      await collapse(page).click()
      await page.mouse.move(4, 4)
    }
    if (held) {
      await waitFor(1)
      await screenshot(page, 'startup')
      const last = prefix + 'high-normal.jpg'
      for (const file of mandatory) if (file !== last) gates[file].release()
      await Promise.all(
        mandatory
          .filter((f) => f !== last)
          .map((f) =>
            page.waitForFunction(
              (f) => performance.getEntriesByType('resource').some((r) => r.name.endsWith('/' + f)),
              f,
            ),
          ),
      )
      await screenshot(page, 'partial')
      assert.equal((await measure()).last.wetLevel, 1)
      release()
    }
    if (fail) {
      await waitFor(1)
      for (
        let i = 0;
        i < 120 && !record.warnings.some((log) => log.includes('Could not load global texture group'));
        i++
      )
        await page.waitForTimeout(100)
      assert(record.warnings.some((log) => log.includes('Could not load global texture group')))
      assert.equal((await measure()).last.wetLevel, 1)
    } else if (low) {
      await waitFor(1)
      await page.waitForTimeout(1200)
      assert(!record.requests.some((f) => f.includes('/static/textures/planets/' + prefix)))
    } else await waitFor(2)
    if (local) await page.waitForFunction((count) => window.__wetReview?.last?.wetInset === count, files.length - 8)
    if (!local && !off)
      assert(!record.requests.some((f) => f.includes('/static/textures/planets/' + prefix + 'strait-')))
    await screenshot(page, name)
    record.graphics = await measure()
    record.renderer = await page.evaluate(() => {
      const gl = document.querySelector('canvas.sceneCanvas').getContext('webgl2')
      const ext = gl.getExtension('WEBGL_debug_renderer_info')
      return ext ? gl.getParameter(ext.UNMASKED_RENDERER_WEBGL) : null
    })
    if (metal) assert(/metal/i.test(record.renderer) && !/swiftshader/i.test(record.renderer))
    record.pose = readPose(record.graphics)
    const pose = record.pose
    console.log(name, pose.focusLonDeg, pose.phaseDeg)
    if (local) {
      closeTo(pose.focusLonDeg, -44.85, 0.001, 'survey longitude')
      closeTo(pose.focusLatDeg, -8.7, 0.001, 'survey latitude')
      for (const f of files) {
        assert(
          record.graphics.textures.some((t) => t.url.endsWith('/' + f)),
          f,
        )
      }
      assert.deepEqual(record.errors, [])
      return
    }
    closeTo(pose.focusLonDeg, -51.516908, 0.001, 'body-fixed longitude')
    closeTo(pose.focusLatDeg, 0, 0.001, 'latitude')
    closeTo(pose.substellarLonDeg, 0.483092, 0.01, 'actual stellar longitude')
    closeTo(pose.northUp, 1, 0.001, 'north')
    closeTo(pose.fractionOfHeight, 0.8, 0.001, 'framing')
    closeTo(pose.fovDeg, 50, 0.001, 'vertical FOV')
    assert(pose.lightRight)
    assert(record.graphics.geometries.includes(-90))
    if (!off) {
      assert.equal(record.graphics.post.toneMapMode, 2)
      assert.equal(record.graphics.post.exposure, 1.5)
    } else assert.equal(record.graphics.post.toneMapMode, undefined)
    if (!fail && !low) {
      for (const f of mandatory) {
        const row = record.graphics.textures.find((t) => t.url.endsWith('/' + f))
        assert(row, 'Missing WebGL upload ' + f)
        assert.equal(row.width, row.height * 2)
        if (held) {
          const coarse = record.graphics.textures.find((t) => t.url.endsWith('/' + f + '.png'))
          assert.equal(coarse.width, report.assets[f].mip.width)
        }
      }
    }
    assert.deepEqual(record.errors, [])
    if (fail || off || low) return
    await expand(page).click()
    await tab(page, 'GUIDES')
    assert.equal(await focusUI(page).inputValue(), 'e')
    const item = await share(page)
    record.snapshot = item.document
    if (restore) {
      assert.deepEqual(item.document.camera, restore.document.camera)
      assert.equal(item.document.player.etSec, restore.document.player.etSec)
    } else await writeFile(join(out, 'share-path.txt'), item.path + '\n')
    return item
  } catch (e) {
    record.graphics = await measure().catch(() => null)
    await page.screenshot({ path: join(out, name + '-error.png') }).catch(() => {})
    throw e
  } finally {
    release()
    await context.close()
  }
}
try {
  const restore = await visit('focus')
  await visit('staged', restore)
  assert(Math.max(...(await compare('focus', 'staged')).mae) < 1)
  assert(Math.max(...(await compare('startup', 'partial')).mae) < 0.1)
  await compare('startup', 'staged')
  if (full || process.argv[3] === 'local') {
    if (files.length > 8) {
      const survey = structuredClone(restore.document)
      survey.camera.yaw += ((51.516908 - 44.85) * Math.PI) / 180
      survey.camera.pitch = (-8.7 * Math.PI) / 180
      survey.camera.radius = 0.005868 * 1.262
      const path =
        '/trappist-1/s/' + deflateRawSync(Buffer.from(JSON.stringify(survey)), { level: 9 }).toString('base64url')
      await writeFile(join(out, 'regional-path.txt'), path + '\n')
      await visit('regional', { path })
    }
  }
  if (full) {
    await visit('restored', restore)
    // Published camera links exercise the original c and d snapshots and the new e view.
    const notes = await readFile('custom-kernels/trappist-1/README.md', 'utf8')
    for (const [id, label, radius] of [
      ['c', 'crossing', 6995],
      ['d', 'cleft', 5026],
      ['e', 'breakwater', 5868],
    ]) {
      const link = notes.split('\n').find((line) => line.startsWith('[' + label + ']: '))
      const path = new URL(link.split(' ')[1]).pathname
      const document = JSON.parse(inflateRawSync(Buffer.from(path.split('/').pop(), 'base64url')))
      if (id === 'e') {
        await visit('breakwater', { path, document })
        continue
      }
      const page = await browser.newPage({ viewport, deviceScaleFactor: 1 })
      const errors = []
      const loaded = new Set()
      page.on('pageerror', (e) => errors.push(e.message))
      page.on('response', (r) => {
        if (r.ok()) loaded.add(new URL(r.url()).pathname)
      })
      try {
        const channels = ['albedo-4k.jpg', 'roughness-4k.png', 'normal-4k.jpg']
        await page.goto(base + path)
        await expand(page).waitFor()
        await page.waitForFunction(() => document.querySelector('canvas.sceneCanvas')?.style.filter === '')
        await screenshot(page, label)
        await expand(page).click()
        await tab(page, 'GUIDES')
        assert.equal(await focusUI(page).inputValue(), id)
        const result = await share(page, id, radius)
        assert.deepEqual(result.document.camera, document.camera)
        assert.equal(result.document.player.etSec, document.player.etSec)
        for (const channel of channels) {
          const map = 'trappist-1' + id + '-' + channel
          assert(loaded.has('/static/textures/planets/' + map), map)
          assert(loaded.has('/static/mips/' + map + '.png'), map)
        }
        assert(![...loaded].some((url) => url.startsWith('/static/textures/planets/trappist-1e-')))
        assert.deepEqual(errors, [])
        report.tests[label] = { snapshot: result.document, errors }
      } finally {
        await page.close()
      }
    }
    await visit('no-post', restore)
    await visit('failure', restore)
    await visit('limited', restore)
    await compare('focus', 'no-post')
    await compare('focus', 'restored')
    await compare('startup', 'failure')
  }
  report.ok = true
} finally {
  await browser.close()
  server.closeAllConnections()
  server.close()
  await writeFile(join(out, 'scene.json'), JSON.stringify(report, null, 2) + '\n')
}
