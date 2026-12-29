import assert from 'node:assert/strict'
import { createHash } from 'node:crypto'
import { readFile } from 'node:fs/promises'
import { basename } from 'node:path'
import { setTimeout as delay } from 'node:timers/promises'

import keplerPack from '../custom-kernels/kepler-47/pack.json' with { type: 'json' }
import trappistPack from '../custom-kernels/trappist-1/pack.json' with { type: 'json' }
import { V1_MARS_VIEW_PAYLOAD } from '../src/snapshot/fixtures/v1SolViews.ts'
import { V2_SOL_MARS_VIEW_PAYLOAD } from '../src/snapshot/fixtures/v2SolViews.ts'

const base = new URL(process.argv[2])
const allowProtectedPreview = process.argv.includes('--allow-protected-preview')
const accessLogin = new URL('/cdn-cgi/access/login', base).pathname
const builtShell = await readFile(new URL('../dist/index.html', import.meta.url), 'utf8')
const entry = builtShell.match(/<script[^>]+src="([^"]+)"/)?.[1]
assert.ok(entry, 'The build should declare a hashed JavaScript entry point')

async function get(path) {
  const url = new URL(path, base)
  const response = await fetch(url, { redirect: 'manual', signal: AbortSignal.timeout(15_000) })
  const location = response.headers.get('location')
  const destination = location ? new URL(location, url) : null
  if (
    allowProtectedPreview &&
    url.pathname === '/' &&
    response.status === 302 &&
    destination?.pathname.startsWith(accessLogin)
  ) {
    console.log('The deployed preview requires Cloudflare Access')
    process.exit(77)
  }
  const details = destination ? ` (redirect to ${destination.origin}${destination.pathname})` : ''
  assert.equal(response.status, 200, `${url.pathname} should be served directly${details}`)
  return response
}

async function checkShell(path) {
  const response = await get(path)
  assert.match(response.headers.get('content-type') ?? '', /text\/html/i, `${path} should serve HTML`)
  assert.ok((await response.text()).includes(entry), `${path} should serve this deployment’s app shell`)
}

// Pages can serve the new shell before its deep links and hashed assets propagate.
async function waitForDeployment(check) {
  for (let attempt = 1; ; attempt++) {
    try {
      await check()
      return
    } catch (error) {
      if (attempt === 12) throw error
      await delay(5_000)
    }
  }
}

const waitForShell = (path) => waitForDeployment(() => checkShell(path))

// Detect protected previews before requesting any deep links.
await waitForShell('/')
async function savedViews(system, names) {
  const notes = await readFile(new URL(`../custom-kernels/${system}/README.md`, import.meta.url), 'utf8')
  return names.map((name) => {
    const link = notes.split('\n').find((line) => line.startsWith('[' + name + ']: '))
    assert.ok(link, 'Missing saved view for ' + name)
    const path = new URL(link.split(' ')[1]).pathname
    assert.ok(path.startsWith(`/${system}/s/`))
    assert.match(path, /^\/[\w-]+\/s\/[\w-]+$/)
    return path
  })
}
await Promise.all(
  [
    '/sol',
    `/${V1_MARS_VIEW_PAYLOAD}`,
    `/s/${V1_MARS_VIEW_PAYLOAD}`,
    `/sol/s/${V2_SOL_MARS_VIEW_PAYLOAD}`,
    '/sol/s/invalid',
    '/trappist-1',
    '/trappist-1/s/invalid',
    ...(await savedViews('trappist-1', ['crossing', 'cleft', 'breakwater', 'offset'])),
    '/kepler-47',
    '/kepler-47/s/invalid',
    ...(await savedViews('kepler-47', [
      'overview',
      'daylight',
      'phone',
      'bend',
      'bend-phone',
      'collar',
      'collar-phone',
    ])),
  ].map(waitForShell),
)

await waitForDeployment(async () => {
  const bundle = await get(entry)
  await bundle.body.cancel()
  assert.match(bundle.headers.get('content-type') ?? '', /javascript/i)
})

for (const path of [
  ...['kepler-47b-', 'kepler-47d-', 'kepler-47c-'].flatMap((prefix) => [
    ...['2048-color.jpg', '2048-optics.png'].flatMap((channel) => [
      '/static/textures/planets/' + prefix + channel,
      '/static/mips/' + prefix + channel + '.png',
    ]),
    '/static/textures/planets/' + prefix + 'crossing.png',
  ]),
  '/static/textures/planets/jupiter-2019/full/color.jpg',
  '/static/textures/planets/jupiter-2019/full/wake.jpg',
  '/static/textures/planets/jupiter-2019/medium/color.jpg',
  '/static/textures/planets/jupiter-2019/medium/optics.jpg',
  '/static/textures/planets/jupiter-2019/preview/color.jpg',
  '/static/textures/planets/jupiter-2019/preview/optics.jpg',
  ...['preview', 'medium', 'full'].flatMap((level) =>
    ['color.jpg', 'optics.jpg', 'rings.png'].map((file) => `/static/textures/planets/saturn-2025/${level}/${file}`),
  ),
  '/static/textures/planets/saturn-ring-coverage.png',
  ...['preview', 'medium', 'full'].flatMap((level) =>
    ['color.png', 'optics.png'].map((file) => '/static/textures/planets/neptune-1989/' + level + '/' + file),
  ),
  ...['preview', 'medium', 'full'].map((level) => `/static/textures/planets/uranus-2022/${level}.png`),
  '/static/textures/planets/uranus-ring-coverage.png',
  ...['weather-small.png', 'optics-small.png', 'weather.png', 'optics.png'].map(
    (file) => `/static/textures/planets/venus/${file}`,
  ),
  ...[
    'albedo.jpg',
    'normal.jpg',
    'roughness.png',
    'water.png',
    'low.png',
    'high.png',
    'low-normal.jpg',
    'high-normal.jpg',
  ].flatMap((channel) => [
    '/static/textures/planets/trappist-1e-' + channel,
    '/static/mips/trappist-1e-' + channel + '.png',
  ]),
  ...['albedo.jpg', 'normal.jpg', 'water.png', 'low.png', 'high.png', 'high-normal.jpg'].map(
    (channel) => '/static/textures/planets/trappist-1e-strait-' + channel,
  ),
  ...['albedo-4k.jpg', 'normal-2k.jpg', 'roughness-2k.png'].flatMap((channel) => [
    '/static/textures/planets/trappist-1f-' + channel,
    '/static/mips/trappist-1f-' + channel + '.png',
  ]),
  ...trappistPack.kernels.map((kernel) => `/static/kernels/${kernel}`),
  ...['b', 'c', 'd'].flatMap((planet) =>
    ['albedo-4k.jpg', 'normal-4k.jpg', 'roughness-4k.png'].flatMap((channel) => {
      const file = `trappist-1${planet}-${channel}`
      return [`/static/textures/planets/${file}`, `/static/mips/${file}.png`]
    }),
  ),
]) {
  const expected = await readFile(new URL(`../dist${path}`, import.meta.url))
  const served = Buffer.from(await (await get(path)).arrayBuffer())
  assert.ok(served.equals(expected), `${path} should match the built asset bytes`)
}

// Check the original files and the content-addressed URLs used by the production worker.
for (const kernel of keplerPack.kernels) {
  const path = `/static/kernels/${kernel}`
  const expected = await readFile(new URL(`../public${path}`, import.meta.url))
  const hash = createHash('sha256').update(expected).digest('hex').slice(0, 20)
  for (const url of [path, `/static/immutable/${hash}/${basename(kernel)}`]) {
    await waitForDeployment(async () => {
      const served = Buffer.from(await (await get(url)).arrayBuffer())
      assert.ok(served.equals(expected), `${url} should match the checked-in kernel bytes`)
    })
  }
}

const wasm = new Uint8Array(await (await get('/static/backend-wasm/dist/tspice_backend_wasm.wasm')).arrayBuffer())
assert.deepEqual([...wasm.slice(0, 4)], [0, 97, 115, 109], 'The worker should receive WebAssembly bytes')

for (const path of ['/orrery-earth-lighting.png', '/static/textures/planets/earth.png']) {
  const asset = await get(path)
  assert.match(asset.headers.get('content-type') ?? '', /image\/png/i, `${path} should serve a PNG`)
  await asset.body.cancel()
}
console.log(`Verified hosted scene routes and assets at ${base.origin}`)
