// Run these checks from the checkout, using isolated builds outside Git.
const fs = require('node:fs'),
  path = require('node:path'),
  assert = require('node:assert/strict')
const { inflateRawSync, deflateRawSync } = require('node:zlib')
const { chromium } = require('@playwright/test')
const { PNG } = require('pngjs')
const { execFileSync } = require('node:child_process')
const sha = (bytes) => require('node:crypto').createHash('sha256').update(bytes).digest('hex')
const [directory, kind, tag, portArg, ...keys] = process.argv.slice(2)
assert(directory && ['before', 'after'].includes(kind) && tag && Number(portArg) > 1024 && Number(portArg) !== 4173)
const port = Number(portArg),
  folder = path.resolve(directory),
  out = path.join(folder, tag)
const before = kind === 'before'
const root = before ? path.join(folder, 'pristine') : process.cwd(),
  dist = before ? path.join(root, 'dist') : path.join(folder, process.env.VENUS_BUILD || 'dist')
const base = 'http://127.0.0.1:' + port
const read = (name) => JSON.parse(fs.readFileSync(path.join(folder, name), 'utf8'))
const stations = read('stations.json').stations
const save = (name, data) => {
  const dest = path.join(out, name)
  fs.mkdirSync(path.dirname(dest), { recursive: true })
  fs.writeFileSync(dest, data)
}
const json = (name, doc) => save(name, JSON.stringify(doc, null, 2) + '\n')
const encode = (doc) =>
  '/' + doc.sceneId + '/s/' + deflateRawSync(JSON.stringify(doc), { level: 9 }).toString('base64url')
const decode = (link) => JSON.parse(inflateRawSync(Buffer.from(link.split('/').at(-1), 'base64url')))
const prefix = '/static/textures/planets/venus'
const frames = {},
  errors = [],
  warnings = []
const meta = { kind, base, tag, started: new Date().toISOString(), hashes: {}, frames, errors, warnings }
function record() {
  json('capture.json', meta)
}
function crop(bytes, name, w = 800, h = w, x = undefined, y = undefined) {
  const p = PNG.sync.read(bytes)
  x ??= (p.width - w) / 2
  y ??= (p.height - h) / 2
  const c = new PNG({ width: w, height: h })
  PNG.bitblt(p, c, x, y, w, h, 0, 0)
  const data = PNG.sync.write(c)
  save(name, data)
  return sha(data)
}
async function verify() {
  const index = fs.readFileSync(path.join(dist, 'index.html'), 'utf8')
  const revision = execFileSync('git', ['rev-parse', 'HEAD'], { encoding: 'utf8' }).trim()
  meta.baseRevision = fs.readFileSync(path.join(folder, 'base-revision.txt'), 'utf8').trim()
  meta.checkout = revision
  meta.diffSHA256 = sha(execFileSync('git', ['diff', 'HEAD', '--', 'src', 'vite.config.ts']))
  meta.sources = {}
  for (const file of [
    'src/scenes/solBodies.ts',
    'src/scene/runtime/initSpiceSceneRuntime.ts',
    'src/scene/runtime/focusAutoZoom.ts',
    ...(before ? [] : ['src/scene/Venus.ts', 'src/scene/venus.glsl', 'src/scenes/venus.ts']),
  ]) {
    const data = fs.readFileSync(path.join(root, file))
    meta.sources[file] = sha(data)
    if (before) assert.equal(meta.sources[file], sha(execFileSync('git', ['show', meta.baseRevision + ':' + file])))
  }
  const urls = [
    '/sol',
    ...[...index.matchAll(/"(\/assets\/index-[^"]+)"/g)].map((m) => m[1]),
    ...Object.entries(read('stations.json').kernels).map(
      ([k, v]) => '/static/immutable/' + v.slice(0, 20) + '/' + path.basename(k),
    ),
    ...(before
      ? [prefix + '.png']
      : fs
          .readdirSync(path.join(dist, prefix))
          .filter((k) => k.endsWith('.png'))
          .map((k) => prefix + '/' + k)),
  ]
  assert(urls.some((k) => k.endsWith('.js')) && urls.some((k) => k.endsWith('.css')))
  for (const url of urls) {
    const response = await fetch(base + url)
    assert(response.ok, url)
    const data = Buffer.from(await response.arrayBuffer()),
      checksum = sha(data)
    assert.equal(checksum, sha(fs.readFileSync(path.join(dist, url === '/sol' ? 'index.html' : url))), url)
    if (url.startsWith(prefix)) assert.equal(checksum, sha(fs.readFileSync(path.join(root, 'public', url))))
    meta.hashes[url] = { bytes: data.length, sha256: checksum }
  }
  assert(before || urls.filter((k) => k.startsWith(prefix)).length >= 4)
  record()
}
function ui(p) {
  const button = (name) => p.getByRole('button', { name })
  const tab = (name) => p.getByRole('tab', { name, exact: true }).click()
  const expand = button('Expand controls'),
    collapse = button('Collapse controls')
  const focus = p.getByRole('combobox', { name: 'Focus' })
  const open = async () => {
    if (await expand.isVisible()) await expand.click()
    await collapse.waitFor()
  }
  const close = async () => {
    if (await collapse.isVisible()) await collapse.click()
    await expand.waitFor()
  }
  async function visit(link, viewport = [1440, 960]) {
    await p.setViewportSize({ width: viewport[0], height: viewport[1] })
    await p.goto(base + link)
    await expand.waitFor()
  }
  async function select(id) {
    await open()
    await tab('GUIDES')
    await focus.selectOption(id)
    await close()
  }
  async function snapshot() {
    await open()
    await tab('SYSTEM')
    await button(/Create snapshot URL/).click()
    const link = new URL((await p.locator('.advancedSnapshotUrlValue').innerText()).trim()).pathname
    await close()
    return { link, doc: decode(link) }
  }
  async function settle(ms = 250) {
    await p.waitForLoadState('networkidle')
    await p.waitForTimeout(ms)
    await p.evaluate(
      () => new Promise((resolve) => requestAnimationFrame(() => requestAnimationFrame(() => resolve()))),
    )
  }
  async function shot(key, expected, cropSize, wait) {
    await settle(wait)
    const bytes = await p.screenshot()
    save(key + '.png', bytes)
    const cropSHA256 = cropSize ? crop(bytes, 'crops/' + key + '.png', cropSize) : undefined
    const canvas = await p.locator('.sceneCanvas').boundingBox()
    const textures = await p.evaluate(() =>
      performance
        .getEntriesByType('resource')
        .filter((e) => e.name.includes('/venus'))
        .map((e) => ({ path: new URL(e.name).pathname, ms: e.duration, transferSize: e.transferSize })),
    )
    const snap = await snapshot()
    const s = (frames[key] = { ...snap, viewport: p.viewportSize(), canvas, textures, sha256: sha(bytes), cropSHA256 })
    record()
    console.log(key, s.doc.focusBodyId, s.doc.camera.radius, s.doc.player.etSec)
    if (expected) {
      assert.equal(s.doc.focusBodyId, expected.focusBodyId)
      sameCamera(s.doc.camera, expected.camera)
      assert(Math.abs(s.doc.player.etSec - expected.player.etSec) < 0.051)
      assert.deepEqual(s.doc.scale, expected.scale)
      assert.deepEqual(s.doc.rendering, expected.rendering)
    }
    if (!before && s.doc.sceneId === 'sol') assert(!textures.some((item) => item.path === prefix + '.png'))
    return s
  }
  return { p, button, tab, expand, collapse, focus, open, close, visit, select, snapshot, settle, shot }
}
function sameCamera(a, b) {
  for (const k of ['target', 'radius', 'yaw', 'pitch', 'lookYaw', 'lookPitch', 'lookRoll'])
    for (const [i, v] of [a[k]].flat().entries())
      assert(Math.abs(v - [b[k]].flat()[i]) < 1e-7, k + ' differs: ' + v + ' vs ' + b[k])
}
async function run(work) {
  assert(!fs.existsSync(path.join(out, 'capture.json')), 'Use a fresh output tag.')
  const { preview } = await import('vite')
  const server = await preview({
    root,
    configFile: false,
    publicDir: false,
    build: { outDir: dist },
    preview: { host: '127.0.0.1', port, strictPort: true },
  })
  let browser
  try {
    await verify()
    browser = await chromium.launch({
      args: [
        '--use-angle=' + (process.env.ANGLE || (process.platform === 'darwin' ? 'metal' : 'swiftshader')),
        '--disable-dev-shm-usage',
        '--enable-unsafe-swiftshader',
      ],
    })
    const page = async () => {
      const p = await browser.newPage({
        deviceScaleFactor: 1,
        reducedMotion: 'reduce',
        viewport: { width: 1440, height: 960 },
      })
      p.on('pageerror', (e) => errors.push(e.message))
      p.on('console', (m) => {
        if (m.type() === 'error') errors.push(m.text().slice(0, 2000))
        if (m.type() === 'warning') warnings.push(m.text().slice(0, 400))
      })
      return ui(p)
    }
    const session = await page()
    meta.browser = browser.version()
    meta.hardware = await session.p.evaluate(() => {
      const gl = document.createElement('canvas').getContext('webgl2'),
        ex = gl.getExtension('WEBGL_debug_renderer_info')
      return {
        gpu: gl.getParameter(ex ? ex.UNMASKED_RENDERER_WEBGL : gl.RENDERER),
        maxTextureSize: gl.getParameter(gl.MAX_TEXTURE_SIZE),
        deviceMemory: navigator.deviceMemory,
        dpr: devicePixelRatio,
      }
    })
    console.log(meta.hardware)
    await work({ ...session, page, browser })
    meta.complete = true
  } finally {
    meta.ended = new Date().toISOString()
    record()
    await browser?.close()
    await server.close()
  }
}
module.exports = {
  run,
  keys,
  base,
  before,
  read,
  meta,
  errors,
  warnings,
  frames,
  stations,
  prefix,
  encode,
  decode,
  save,
  json,
  sha,
  sameCamera,
  crop,
}
