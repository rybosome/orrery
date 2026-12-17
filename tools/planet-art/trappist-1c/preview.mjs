#!/usr/bin/env node
// Reproducible material reviews using Orrery's local preview and its unmodified BodyMesh.
// Isolated source mirror. Signed phase extends the existing range. --warm rides
// the same shader and texture path with the destination scene's light and
// the planet’s polar and terminator settings. No orbital model or postprocessing here.
// Commands are the same WebGL preview and browser used by pnpm planet:preview.
// Drive only its phase slider, normal checkbox, reset button and OrbitControls.
import { spawn } from 'node:child_process'
import { once } from 'node:events'
import { createReadStream, existsSync } from 'node:fs'
import { cp, mkdir, mkdtemp, readFile, rm, stat, symlink, writeFile } from 'node:fs/promises'
import { tmpdir } from 'node:os'
import { createHash } from 'node:crypto'
import { createRequire } from 'node:module'
import { basename, join, resolve } from 'node:path'
import { createInterface } from 'node:readline'
import { fileURLToPath, pathToFileURL } from 'node:url'
import { parseArgs } from 'node:util'

const string = { type: 'string' }
const { values } = parseArgs({
  options: {
    maps: string,
    out: string,
    size: string,
    'normal-scale': string,
    roughness: string,
    'radius-km': string,
    views: string,
    repo: string,
    phase: string,
    custom: { ...string, multiple: true },
    help: { type: 'boolean' },
    blender: { type: 'boolean' },
    junction: string,
    'junction-phase': string,
    notch: string,
    crest: string,
    surface: string,
    warm: { type: 'boolean' },
    startup: { type: 'boolean' },
    detail: string,
  },
})
const standard = values.blender
  ? 'matched,full,quarter,grazing,reverse,far,east,west,north,south,seam-detail,distant,detail,junction,crest,unlit-normal'
  : 'matched,default,full,half,grazing,opposite,north,south,seam,distant,detail'
if (values.help) {
  console.log(`node tools/planet-art/trappist-1c/preview.mjs --maps DIR --out DIR [--size 1024] [--normal-scale 1.75]
  [--roughness 1] [--phase 39] [--repo /path/to/orrery] [--warm] [--startup]
  [--views ${standard}] [--custom myshot,-90,15,1.15,65]
  [--blender [--radius-km 6995] [--junction=6.6,-0.28,500] [--detail=4,-3,4950] [--crest=-25,16,1480]
      [--junction-phase 51] [--notch=7.1,-0.6,175]]

DIR contains albedo.png or albedo.jpg, normal.png or normal.jpg and roughness.png.
Also supports far, unlit-normal (same as matched, normal map off), east, west, reverse, seam-detail.
--warm imports the TRAPPIST-1 scene light, night settings and high-detail sampler.
Select --surface b or --surface c (default) for those settings.
--startup runs the Vite build's mip generator on the compressed textures first.
It shows the first-frame inputs only. The asynchronous fade is outside this test.
The focus view fits 80% at 50 degrees like Orrery's body-fixed pose.
Omit --views to get the standard list or just your --custom views.
Repeat --custom NAME,LONGITUDE,LATITUDE,RADII,PHASE for extra views.
Longitude increases eastward. -90 degrees is the default central meridian.
Matched is a centered capture of a larger canvas, preserving camera distance,
with a disk of 91% frame height. Default and the stock full/grazing/far/detail
are framed as in preview.ts. --phase controls matched/opposite/poles/seam/distant.
--blender aligns full, quarter, grazing, far, poles, east, west and seam with
the 91% globe cameras in blender.py. Distant is 18% and zooms use the same
central ground scale with the preview's native 35 degree field of view.
--junction, --notch, --crest and --detail take Blender's EAST_OFFSET,LATITUDE,WIDTH_KM, measured
from the default -90 degree camera meridian, as distinct from --custom.
Set --radius-km when using those ground widths for another world.
Only new files are written. Reuse an output directory to add other views.`)
  process.exit()
}
if (!values.maps || !values.out) throw Error('Specify --maps and --out. See --help.')
const repo = values.repo ? resolve(values.repo) : fileURLToPath(new URL('../../../', import.meta.url))
if (!existsSync(join(repo, 'scripts/planet-preview.mjs'))) throw Error('Specify the Orrery checkout with --repo')
const requireRepo = createRequire(join(repo, 'package.json'))
const { chromium } = requireRepo('@playwright/test')
const maps = resolve(values.maps)
const out = resolve(values.out)
const size = Number(values.size ?? 1024)
if (!Number.isInteger(size) || size < 128 || size > 4096) throw Error('Choose integer --size 128…4096')
const phase = Number(values.phase ?? 39)
const tanHalf = Math.tan((17.5 * Math.PI) / 180)
const radiusKm = Number(values['radius-km'] ?? 6995)
if (!Number.isFinite(radiusKm) || radiusKm <= 0) throw Error('Expected a positive --radius-km')
const frame = values.blender ? [0.91] : []
const polePhase = values.blender ? 58 : phase
if ((values.junction || values.detail || values.crest || values.notch || values['junction-phase']) && !values.blender)
  throw Error('Use --blender for local widths')
const local = (spec, angle) => {
  const parts = spec.split(',').map(Number)
  const [east, lat, width] = parts
  if (parts.length !== 3 || Math.abs(east) > 180 || !(width > 0)) throw Error('Expected EAST,LAT,WIDTH_KM')
  return [((east + 450) % 360) - 180, lat, 1 + width / (2 * radiusKm * tanHalf), angle]
}
const normalScale = Number(values['normal-scale'] ?? 1.75)
const roughness = Number(values.roughness ?? 1)
const albedo = ['albedo.png', 'albedo.jpg', 'albedo.jpeg'].map((f) => join(maps, f)).find((f) => existsSync(f))
const normal = existsSync(join(maps, 'normal.png')) ? join(maps, 'normal.png') : join(maps, 'normal.jpg')
const rough = join(maps, 'roughness.png')
if (!albedo || !existsSync(normal) || !existsSync(rough)) throw Error('Missing a surface map in ' + maps)

// [east longitude, latitude, radius in body radii, phase, optional target disk fraction]
const cameras = new Map(
  Object.entries({
    matched: [-90, 0, 4.3, phase, 0.91],
    reverse: [-90, 0, 4.3, -phase, 0.91],
    focus: [-90, 0, Math.hypot(1, 1 / (0.8 * Math.tan((25 * Math.PI) / 180))), phase],
    'unlit-normal': [-90, 0, 4.3, phase, 0.91],
    default: [-90, 0, 4.3, 65],
    full: [-90, 0, 4.3, 0, ...frame],
    half: [-90, 0, 4.3, 90, ...frame],
    quarter: [-90, 0, 4.3, 90, ...frame],
    grazing: [-90, 0, 4.3, 105, ...frame],
    opposite: [90, 0, 4.3, phase, ...frame],
    far: [90, 0, 4.3, values.blender ? phase : 65, ...frame],
    north: [-90, 90, 4.3, polePhase, ...frame],
    south: [-90, -90, 4.3, polePhase, ...frame],
    seam: [-180, 0, 4.3, phase, ...frame],
    'seam-detail': local('-90,0,2400', 55),
    east: [0, 0, 4.3, phase, ...frame],
    west: [-180, 0, 4.3, phase, ...frame],
    distant: [-90, 0, values.blender ? Math.hypot(1, 1 / (tanHalf * 0.18)) : 22, phase],
    detail: values.blender ? local(values.detail ?? '4,-3,4950', 62) : [-90, 0, 1.6, 65],
  }),
)
if (values.blender) {
  const junctionPhase = Number(values['junction-phase'] ?? 51)
  cameras.set('junction', local(values.junction ?? '6.6,-0.28,500', junctionPhase))
  cameras.set('notch', local(values.notch ?? '7.1,-0.6,175', junctionPhase))
  cameras.set('crest', local(values.crest ?? '-25,16,1480', 61))
}
const views = (values.views ?? (values.custom ? '' : standard)).split(',').filter(Boolean)
for (const spec of values.custom ?? []) {
  const [name, ...parts] = spec.split(',')
  if (!/^[a-zA-Z0-9_-]+$/.test(name) || cameras.has(name) || parts.length !== 4)
    throw Error('Expected unique NAME,LON,LAT,RADII,PHASE for --custom')
  cameras.set(name, parts.map(Number))
  views.push(name)
}
if (!views.length || views.length !== new Set(views).size) throw Error('Choose distinct views')
for (const name of views) {
  const camera = cameras.get(name)
  if (!camera) throw Error('Unknown view ' + name)
  const [lon, lat, distance, angle] = camera
  if (
    !camera.every(Number.isFinite) ||
    Math.abs(lon) > 180 ||
    Math.abs(lat) > 90 ||
    distance < 1.02 ||
    distance > 25 ||
    angle < -180 ||
    angle > 180
  )
    throw Error('Out of range for ' + name)
  if (existsSync(join(out, name + '.png'))) throw Error('Will not overwrite ' + name + '.png in ' + out)
}

const warm = !!values.warm
const surface = values.surface ?? 'c'
if (!['b', 'c'].includes(surface)) throw Error('Expected --surface b or c')
const capture = { warm, size, normalScale, roughness, radiusKm, views: {}, sources: {} }
async function fingerprint(file) {
  const hash = createHash('sha256')
  for await (const chunk of createReadStream(file)) hash.update(chunk)
  return [basename(file), hash.digest('hex')]
}
capture.textureSha256 = Object.fromEntries(await Promise.all([albedo, normal, rough].map(fingerprint)))

async function startupMaps(dir, files) {
  // The public map names in the production app have no effect on these mips.
  // Use the Vite plugin's threshold and the exact encoder/decoder it imports.
  const { mip } = await import(pathToFileURL(join(dir, 'scripts/planet-mips.mjs')).href)
  const publicDir = join(dir, 'public')
  await mkdir(publicDir)
  const sizes = await Promise.all(files.map((file) => stat(file).then((s) => s.size)))
  await Promise.all(files.map((file) => symlink(file, join(publicDir, basename(file)))))
  const result = []
  const failures = []
  const bytes = {}
  const cwd = process.cwd()
  try {
    process.chdir(dir) // mip() expects the Vite build root, relative to cwd.
    for (const [i, file] of files.entries()) {
      const name = basename(file)
      if (sizes[i] <= 500000 || !/\.(jpg|png)$/.test(name)) {
        result.push(file)
        bytes[name] = sizes[i]
        continue
      }
      try {
        const data = mip(name)
        const out = join(dir, name + '.png')
        await writeFile(out, data, { flag: 'wx' })
        bytes[basename(out)] = data.length
        result.push(out)
      } catch (error) {
        failures.push(name + ': ' + error.message)
      }
    }
  } finally {
    process.chdir(cwd)
  }
  if (failures.length) throw Error('Orrery startup mip generation failed. ' + failures.join(' / '))
  capture.startup = { bytes, sourceSha256: capture.textureSha256 }
  capture.textureSha256 = Object.fromEntries(await Promise.all(result.map(fingerprint)))
  console.log('First-frame bytes', bytes)
  return result
}

async function prepare(dir) {
  // Never modify the checkout or share a Vite cache with an active viewer.
  const resources = [
    'src',
    'scripts/planet-preview.mjs',
    'package.json',
    'tsconfig.json',
    'tsconfig.app.json',
    'tsconfig.node.json',
    'tsconfig.typecheck.json',
  ]
  if (warm) resources.push('custom-kernels/trappist-1/model/model.json', 'custom-kernels/trappist-1/pack.json')
  if (values.startup) resources.push('scripts/planet-mips.mjs', 'vite.config.ts')
  await Promise.all(resources.map((f) => cp(join(repo, f), join(dir, f), { recursive: true })))
  await symlink(join(repo, 'node_modules'), join(dir, 'node_modules'), 'dir')
  const anchor = (text, from, to) => {
    if (text.split(from).length !== 2) throw Error('Incompatible Orrery source at ' + from)
    return text.replace(from, to)
  }
  const source = async (file) => {
    const s = await readFile(join(dir, file), 'utf8')
    capture.sources[file] = createHash('sha256').update(s).digest('hex')
    return s
  }
  const client = 'src/planet-preview/preview.ts',
    page = 'src/planet-preview/index.html',
    server = 'scripts/planet-preview.mjs'
  let [ts, html, js] = await Promise.all([
    source(client),
    source(page),
    source(server),
    source('src/scene/BodyMesh.ts'),
    source('src/scene/loadTextureCached.ts'),
    source(warm ? 'src/scenes/trappist1.ts' : 'src/scenes/sol.ts'),
  ])
  if (values.startup) {
    const [config] = await Promise.all([source('vite.config.ts'), source('scripts/planet-mips.mjs')])
    if (!config.includes('size > 500_000')) throw Error('Check Orrery mip threshold in vite.config.ts')
  }
  js = anchor(js, "cacheDir: 'node_modules/.vite-planet-preview'", "cacheDir: '.cache-preview'")
  html = anchor(html, 'id="phase" type="range" min="0"', 'id="phase" type="range" min="-180"')
  // Record what actually reached the renderer, independently of the request.
  ts = anchor(
    ts,
    'renderer.render(scene, camera)',
    `renderer.render(scene, camera)
  if (body) document.body.dataset.measurement = JSON.stringify({
    position: camera.position.toArray(), phase: angle, fov: camera.fov,
    mapWidth: body.mesh.material.map?.image.width, mapHeight: body.mesh.material.map?.image.height,
    maxTextureSize: renderer.capabilities.maxTextureSize,
  })`,
  )
  if (views.includes('focus')) {
    html = anchor(html, '<aside>', '<aside><input type="checkbox" id="focus" />')
    ts = anchor(
      ts,
      'function reset() {',
      `function reset() {
  camera.fov = document.querySelector<HTMLInputElement>('#focus')!.checked ? 50 : 35
  camera.updateProjectionMatrix()`,
    )
  }
  if (warm) {
    ts = anchor(
      ts,
      "import { SOL_SCENE } from '../scenes/sol.js'",
      "import { TRAPPIST1_SCENE } from '../scenes/trappist1.js'",
    )
    ts = anchor(
      ts,
      'const { primaryLight, viewer } = SOL_SCENE',
      `const { primaryLight, viewer } = TRAPPIST1_SCENE
const referenceSurface = TRAPPIST1_SCENE.bodies.find(body=>body.id==='${surface}')!.style.appearance!.surface
const {highDetail, nightAlbedo, terminatorTwilight} = referenceSurface
if (!highDetail || nightAlbedo == null || terminatorTwilight == null || viewer.cameraFovDeg !== 50) throw Error('Check TRAPPIST-1 material/pose settings')
document.body.dataset.profile=JSON.stringify({color:primaryLight.color,intensity:primaryLight.intensity,ambient:viewer.ambientLightIntensity,highDetail,nightAlbedo,terminatorTwilight})`,
    )
    ts = anchor(ts, "color: '#ffffff',", "color: '#ffffff', highDetail, nightAlbedo, terminatorTwilight,")
    ts = anchor(
      ts,
      'renderer.render(scene, camera)',
      `body?.update?.({sunDirWorld:light.position.clone().normalize(),etSec:0})
  renderer.render(scene, camera)`,
    )
  } else {
    ts = anchor(
      ts,
      'const { primaryLight, viewer } = SOL_SCENE',
      `const { primaryLight, viewer } = SOL_SCENE
document.body.dataset.profile=JSON.stringify({color:primaryLight.color,intensity:primaryLight.intensity,ambient:viewer.ambientLightIntensity,highDetail:false})`,
    )
  }
  await Promise.all(
    [
      [client, ts],
      [page, html],
      [server, js],
    ].map(([f, s]) => writeFile(join(dir, f), s)),
  )
}

const dir = await mkdtemp(join(tmpdir(), 'crossing-preview-'))
try {
  await prepare(dir)
  const inputs = [albedo, normal, rough]
  const files = values.startup ? await startupMaps(dir, inputs) : inputs
  const server = spawn(
    process.execPath,
    [
      'scripts/planet-preview.mjs',
      '--no-open',
      '--albedo',
      files[0],
      '--normal',
      files[1],
      '--roughness-map',
      files[2],
      '--normal-scale',
      String(normalScale),
      '--roughness',
      String(roughness),
      '--phase',
      '65',
    ],
    { cwd: dir, stdio: ['ignore', 'pipe', 'inherit'] },
  )
  const stop = () => {
    if (server.exitCode === null && !server.signalCode) server.kill()
  }
  process.once('SIGINT', stop)
  process.once('SIGTERM', stop)
  let browser
  try {
    let url
    for await (const line of createInterface({ input: server.stdout })) {
      if (line.startsWith('Planet preview: http://127.0.0.1:')) {
        url = line.substring('Planet preview: '.length)
        break
      }
    }
    if (!url) throw Error('Orrery preview did not start')
    browser = await chromium.launch({ args: ['--use-angle=swiftshader', '--enable-unsafe-swiftshader'] })
    const page = await browser.newPage({ viewport: { width: size, height: size } })
    page.setDefaultTimeout(90000)
    const errors = []
    page.on('pageerror', (error) => errors.push(error.message))
    page.on('console', (m) => {
      if (m.type() === 'error' || /CONTEXT_LOST|INVALID_VALUE|OUT_OF_MEMORY/.test(m.text())) errors.push(m.text())
    })
    await page.goto(url + '?view=review')
    await page.locator('body[data-state="ready"],body[data-state="error"]').waitFor()
    const warning = await page.locator('#warning').textContent()
    if (warning) console.warn(warning)
    const canvas = page.locator('canvas')
    const body = page.locator('body')
    const revision = await body.getAttribute('data-revision')
    const check = async () => {
      const status = await body.getAttribute('data-state')
      if (status !== 'ready' || revision !== (await body.getAttribute('data-revision')))
        throw Error((await page.locator('#error').textContent()) || 'Surface changed during capture')
      if (errors.length) throw Error(errors.join('\n'))
    }
    await check()
    capture.profile = JSON.parse(await body.getAttribute('data-profile'))
    capture.chromium = browser.version()
    await mkdir(out, { recursive: true })
    console.log('Orrery', { warm, size, normalScale, roughness, maps })
    let current = size
    for (const name of views) {
      const [lon, lat, distance, angle, target] = cameras.get(name)
      const diameter = 1 / (Math.sqrt(distance ** 2 - 1) * tanHalf)
      const margin = target ? Math.round((size * (target / diameter - 1)) / 2) : 0
      const side = size + 2 * margin
      if (side !== current) {
        await page.setViewportSize({ width: side, height: side })
        await page.locator('canvas[width="' + side + '"]').waitFor()
        current = side
      }
      // Capture mode hides the controls with CSS. Their input handlers remain live.
      if (views.includes('focus')) {
        const focus = page.locator('#focus')
        if ((await focus.isChecked()) !== (name === 'focus')) await focus.dispatchEvent('click')
      }
      await page.locator('#reset').dispatchEvent('click')
      await page.locator('#phase').fill(String(angle), { force: true })
      const relief = page.locator('#relief')
      if ((await relief.isChecked()) !== (name !== 'unlit-normal')) await relief.dispatchEvent('click')
      // Three r160 OrbitControls turns one revolution per canvas height.
      const relative = lon + 90
      const dx = (-(relative >= 180 ? relative - 360 : relative) * side) / 360
      const dy = (lat * side) / 360
      if (dx || dy) {
        await page.mouse.move((side - dx) / 2, (side - dy) / 2)
        await page.mouse.down()
        await page.mouse.move((side + dx) / 2, (side + dy) / 2)
        await page.mouse.up()
      }
      if (distance !== 4.3) {
        // Invert orbit's 0.95^(pixels/100) wheel response, without mutating the camera.
        const deltaY = (100 * Math.log(distance / 4.3)) / -Math.log(0.95)
        await canvas.dispatchEvent('wheel', { deltaY, deltaMode: 0, clientX: side / 2, clientY: side / 2 })
      }
      const height = name === 'junction' || name === 'notch' ? Math.round((size * 2) / 3) : size
      const png =
        margin || height !== size
          ? await page.screenshot({
              clip: { x: margin, y: margin + Math.floor((size - height) / 2), width: size, height },
            })
          : await canvas.screenshot()
      await check()
      const measured = JSON.parse(await body.getAttribute('data-measurement'))
      const { position, mapWidth, mapHeight, maxTextureSize } = measured
      Object.assign(capture, { mapWidth, mapHeight, maxTextureSize })
      if (!mapWidth || mapWidth > maxTextureSize) throw Error('Could not verify textures at native resolution')
      const r = Math.PI / 180
      const axis = [Math.cos(lon * r) * Math.cos(lat * r), Math.sin(lon * r) * Math.cos(lat * r), Math.sin(lat * r)]
      const axisError = Math.hypot(...axis.map((v, i) => v - position[i] / distance))
      if (axisError > 0.00001 || Math.abs(measured.phase - angle) > 0.001)
        throw Error('Camera mismatch for ' + name + ' ' + JSON.stringify(measured))
      const file = join(out, name + '.png')
      await writeFile(file, png, { flag: 'wx' })
      capture.views[name] = {
        lon,
        lat,
        distance,
        phase: angle,
        width: size,
        height,
        fov: measured.fov,
        position,
        margin,
      }
      console.log(name, lon, lat, distance, angle, file)
    }
    const manifest = join(
      out,
      existsSync(join(out, 'capture.json')) ? 'capture-' + Date.now() + '.json' : 'capture.json',
    )
    capture.sources = Object.fromEntries(
      Object.keys(capture.sources)
        .sort()
        .map((file) => [file, capture.sources[file]]),
    )
    await writeFile(manifest, JSON.stringify(capture, null, 2) + '\n', { flag: 'wx' })
  } finally {
    const closing = server.exitCode === null && !server.signalCode ? once(server, 'exit') : undefined
    stop()
    await Promise.all([browser?.close(), closing])
  }
} finally {
  await rm(dir, { recursive: true, force: true })
}
