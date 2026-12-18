import { existsSync, createReadStream } from 'node:fs'
import { join, resolve, extname } from 'node:path'
import { readFile } from 'node:fs/promises'
import { createServer } from 'node:http'
import { inflateRawSync } from 'node:zlib'
import assert from 'node:assert/strict'
import { createRequire } from 'node:module'
const dist = resolve('dist'),
  out = resolve(process.argv[2]),
  report = { comparisons: {} }
const { PNG } = createRequire(resolve('package.json'))('pngjs')
const closeTo = (a, b, t, what) => assert(Math.abs(a - b) < t, what + ': ' + a + ' differs from ' + b)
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

async function share(page, body = 'e', radiusKm = 5868) {
  await tab(page, 'SYSTEM')
  await page.getByRole('button', { name: /Create snapshot URL/ }).click()
  const url = new URL(await page.locator('.advancedSnapshotUrlValue').innerText())
  const path = url.pathname
  assert.match(path, /^\/trappist-1\/s\/[\w-]+$/)
  const document = JSON.parse(inflateRawSync(Buffer.from(path.split('/').pop(), 'base64url')))
  assert.equal(document.focusBodyId, body)
  assert.equal(document.v, 2)
  assert.equal(document.sceneId, 'trappist-1')
  assert.equal(document.camera.orbitUp, 'y')
  assert.equal(document.player.playing, false)
  assert.equal(document.scale.planetScaleMultiplier, 1)
  assert.equal(document.scale.cameraFovDeg, 50)
  closeTo(
    document.camera.radius,
    (radiusKm / 1e6) * Math.hypot(1, 1 / (0.8 * Math.tan((Math.PI * 25) / 180))),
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

export {
  compare,
  serve,
  report,
  frame,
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
}
