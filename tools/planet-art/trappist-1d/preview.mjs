#!/usr/bin/env node
// The Cleft · Derived from the #73 review harness for The Crossing.
// Reproducible material reviews using Orrery's local preview and unmodified BodyMesh
// unless --test-terminator explicitly selects the isolated shader-order experiment.
// Isolated source mirror. Signed phase extends the existing range. d uses the
// destination scene's polar and terminator settings. --warm selects the actual
// scene light. No orbital model or postprocessing here.
// Commands are the same WebGL preview and browser used by pnpm planet:preview.
// Camera and geometry use OrbitControls and unmodified BodyMesh. For d's
// low-altitude views a fixed equatorial star replaces camera-relative lighting.
import { spawn } from 'node:child_process'
import { once } from 'node:events'
import { createReadStream, existsSync } from 'node:fs'
import { cp, mkdir, mkdtemp, readFile, rm, stat, symlink, writeFile } from 'node:fs/promises'
import { createHash } from 'node:crypto'
import { createRequire } from 'node:module'
import { basename, join, resolve } from 'node:path'
import { createInterface } from 'node:readline'
import { pathToFileURL } from 'node:url'
import { defaultRepo } from './scene-mips.mjs'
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
    tint: string,
    warm: { type: 'boolean' },
    'stock-neutral': { type: 'boolean' },
    'test-terminator': { type: 'boolean' },
    startup: { type: 'boolean' },
    detail: string,
    wedge: string,
    rim: string,
    bronze: string,
    'wedge-phase': string,
    'bronze-phase': string,
    'detail-phase': string,
  },
})
const standard = values.blender
  ? 'matched,full,quarter,grazing,reverse,far,east,west,north,south,seam-detail,distant,detail,wedge,rim,bronze,unlit-normal,focus'
  : 'matched,default,full,half,grazing,opposite,north,south,seam,distant,detail'
if (values.help) {
  console.log(`node src/preview.mjs --maps DIR --out DIR [--size 1024] [--normal-scale 1.6]
  [--roughness 1] [--phase 44] [--repo /path/to/orrery] [--warm] [--tint ffffff] [--startup]
  [--views ${standard}] [--custom myshot,-90,15,1.15,65]
  [--blender [--radius-km 5026] [--wedge=16.92,4.69,1200] [--rim=16.48,5.32,320]
    [--detail=13,1,4200] [--bronze=8,35.6,1200]]

DIR contains albedo.png or albedo.jpg, normal.png or normal.jpg and roughness.png.
Also supports far, unlit-normal (same as matched, normal map off), east, west, reverse, seam-detail.
--warm imports the TRAPPIST-1 scene light, night settings and high-detail sampler.
--tint optionally tests a six-digit sRGB texture tint with --warm.
Select --surface b, c or d (default). Each planet uses its own scene profile.
Neutral d requests the scene's high detail and geometric terminator. Use --stock-neutral
for the plain Sol light. --test-terminator tests moving the geometric mask before
Three's physical material reads the albedo. This experiment is not the released shader.
Quarter and grazing move the camera to keep the star stationary for d.
The four named detail shots use this equatorial star. Optional --wedge-phase
(also rim), --detail-phase or --bronze-phase overrides use camera-relative light.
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
--wedge, --rim, --bronze and --detail take Blender's EAST_OFFSET,LATITUDE,WIDTH_KM, measured
from the default -90 degree camera meridian, as distinct from --custom.
Set --radius-km when using those ground widths for another world.
Only new files are written. Reuse an output directory to add other views.`)
  process.exit()
}
if (!values.maps || !values.out) throw Error('Specify --maps and --out. See --help.')
const repo = resolve(values.repo ?? defaultRepo)
if (!existsSync(join(repo, 'scripts/planet-preview.mjs'))) throw Error('Specify the Orrery checkout with --repo')
const requireRepo = createRequire(join(repo, 'package.json'))
const { chromium } = requireRepo('@playwright/test')
const maps = resolve(values.maps)
const out = resolve(values.out)
const size = Number(values.size ?? 1024)
if (!Number.isInteger(size) || size < 128 || size > 4096) throw Error('Choose integer --size 128…4096')
const surface = values.surface ?? 'd'
if (!['b', 'c', 'd'].includes(surface)) throw Error('Expected --surface b, c or d')
const phase = Number(values.phase ?? { b: 53, c: 39, d: 44 }[surface])
const tanHalf = Math.tan((17.5 * Math.PI) / 180)
const radiusKm = Number(values['radius-km'] ?? { b: 7119, c: 6995, d: 5026 }[surface])
if (!Number.isFinite(radiusKm) || radiusKm <= 0) throw Error('Expected a positive --radius-km')
const frame = values.blender ? [0.91] : []
const polePhase = values.blender ? 58 : phase
if (
  (values.junction ||
    values.detail ||
    values.crest ||
    values.notch ||
    values.wedge ||
    values.rim ||
    values.bronze ||
    values['junction-phase'] ||
    values['wedge-phase'] ||
    values['detail-phase'] ||
    values['bronze-phase']) &&
  !values.blender
)
  throw Error('Use --blender for local widths')
const local = (spec, angle) => {
  const parts = spec.split(',').map(Number)
  const [east, lat, width] = parts
  if (parts.length !== 3 || Math.abs(east) > 180 || !(width > 0)) throw Error('Expected EAST,LAT,WIDTH_KM')
  return [((east + 450) % 360) - 180, lat, 1 + width / (2 * radiusKm * tanHalf), angle]
}
const normalScale = Number(values['normal-scale'] ?? { b: 1.7, c: 1.75, d: 1.6 }[surface])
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
    quarter: [surface === 'd' ? ((phase + 360) % 360) - 180 : -90, 0, 4.3, 90, ...frame],
    grazing: [surface === 'd' ? ((phase + 345) % 360) - 180 : -90, 0, 4.3, 105, ...frame],
    opposite: [90, 0, 4.3, phase, ...frame],
    far: [90, 0, 4.3, values.blender ? phase : 65, ...frame],
    north: [-90, 90, 4.3, polePhase, ...frame],
    south: [-90, -90, 4.3, polePhase, ...frame],
    seam: [-180, 0, 4.3, phase, ...frame],
    'seam-detail': local('-90,0,2400', 55),
    east: [0, 0, 4.3, phase, ...frame],
    west: [-180, 0, 4.3, phase, ...frame],
    distant: [-90, 0, values.blender ? Math.hypot(1, 1 / (tanHalf * 0.18)) : 22, phase],
    detail: values.blender
      ? local(values.detail ?? (surface === 'd' ? '13,1,4200' : '4,-3,4950'), Number(values['detail-phase'] ?? 62))
      : [-90, 0, 1.6, 65],
  }),
)
if (values.blender) {
  const junctionPhase = Number(values['junction-phase'] ?? 51)
  cameras.set('junction', local(values.junction ?? '6.6,-0.28,500', junctionPhase))
  cameras.set('notch', local(values.notch ?? '7.1,-0.6,175', junctionPhase))
  cameras.set('crest', local(values.crest ?? '-25,16,1480', 61))
  const wedgePhase = Number(values['wedge-phase'] ?? 51)
  cameras.set('wedge', local(values.wedge ?? '16.92,4.69,1200', wedgePhase))
  cameras.set('rim', local(values.rim ?? '16.48,5.32,320', wedgePhase))
  cameras.set('bronze', local(values.bronze ?? '8,35.6,1200', Number(values['bronze-phase'] ?? 61)))
}
const views = (values.views ?? (values.custom ? '' : standard)).split(',').filter(Boolean)
const fixed = new Set()
if (surface === 'd' && values.blender) {
  const toRad = Math.PI / 180
  for (const name of ['detail', 'wedge', 'rim', 'bronze']) {
    if (values[(name === 'rim' ? 'wedge' : name) + '-phase'] !== undefined) continue
    const camera = cameras.get(name)
    const [lon, lat] = camera
    camera[3] = Math.acos(Math.cos((lon + 90 - phase) * toRad) * Math.cos(lat * toRad)) / toRad
    fixed.add(name)
  }
}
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
if (warm && values['stock-neutral']) throw Error('Choose --warm or --stock-neutral')
const twilight = warm || (surface === 'd' && !values['stock-neutral'])
if (values['test-terminator'] && !twilight) throw Error('Choose a profile with night albedo')
const tint = '#' + (values.tint ?? 'ffffff').replace(/^#/, '').toLowerCase()
if (!/^#[a-f0-9]{6}$/.test(tint) || (values.tint && !warm)) throw Error('Use --warm --tint RRGGBB')
const capture = { surface, warm, tint, size, normalScale, roughness, radiusKm, views: {}, sources: {} }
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
  if (twilight) resources.push('custom-kernels/trappist-1/model/model.json', 'custom-kernels/trappist-1/pack.json')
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
    ...(!warm && twilight ? [source('src/scenes/trappist1.ts')] : []),
  ])
  if (values.startup) {
    const [config] = await Promise.all([source('vite.config.ts'), source('scripts/planet-mips.mjs')])
    if (!config.includes('size > 500_000')) throw Error('Check Orrery mip threshold in vite.config.ts')
  }
  if (values['test-terminator']) {
    // This modifies only the temporary source mirror. Stock Three r160 copies
    // diffuseColor into material.diffuseColor before lights_fragment_begin.
    const file = 'src/scene/BodyMesh.ts'
    const code = await source(file)
    const begin = code.indexOf('const restoreTerminatorDarkening =')
    const end = code.indexOf('onBeforeCompileRestores.push(restoreTerminatorDarkening)')
    const part = code.slice(begin, end)
    if (begin < 0 || end <= begin || part.split('#include <lights_fragment_begin>').length !== 3)
      throw Error('Review current BodyMesh before testing the terminator')
    const patched =
      code.slice(0, begin) +
      part.replaceAll('#include <lights_fragment_begin>', '#include <lights_physical_fragment>') +
      code.slice(end)
    capture.experiment = {
      label: 'Unreleased terminator-order test',
      bodyMeshSha256: createHash('sha256').update(patched).digest('hex'),
    }
    console.warn(capture.experiment.label)
    await writeFile(join(dir, file), patched)
  }
  js = anchor(js, "cacheDir: 'node_modules/.vite-planet-preview'", "cacheDir: '.cache-preview'")
  html = anchor(html, 'id="phase" type="range" min="0"', 'id="phase" type="range" min="-180"')
  // Record what actually reached the renderer, independently of the request.
  ts = anchor(
    ts,
    'renderer.render(scene, camera)',
    `renderer.render(scene, camera)
  if (body) document.body.dataset.measurement = JSON.stringify({
    position: camera.position.toArray(), phase: angle, fov: camera.fov, sun: light.position.clone().normalize().toArray(),
    segments: body.mesh.geometry.parameters.widthSegments, tint: '#'+body.mesh.material.color.getHexString(),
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
  if (fixed.size) {
    html = anchor(html, '<aside>', '<aside><input type="checkbox" id="fixed-star" />')
    ts = anchor(
      ts,
      '.multiplyScalar(1000)',
      `.multiplyScalar(1000)
  if (document.querySelector<HTMLInputElement>('#fixed-star')!.checked) {
    const az = THREE.MathUtils.degToRad(${phase - 90})
    light.position.set(Math.cos(az), Math.sin(az), 0).multiplyScalar(1000)
  }`,
    )
  }
  if (twilight) {
    ts = anchor(
      ts,
      "import { SOL_SCENE } from '../scenes/sol.js'",
      "import { TRAPPIST1_SCENE } from '../scenes/trappist1.js'" +
        (warm ? '' : "\nimport { SOL_SCENE } from '../scenes/sol.js'"),
    )
    ts = anchor(
      ts,
      'const { primaryLight, viewer } = SOL_SCENE',
      `const { primaryLight, viewer } = ${warm ? 'TRAPPIST1_SCENE' : 'SOL_SCENE'}
const lookup = (id:string) => TRAPPIST1_SCENE.bodies.find(body=>body.id===id)!.style.appearance!.surface
const {highDetail, nightAlbedo, terminatorTwilight} = lookup('${surface}')
if (!highDetail || nightAlbedo == null || terminatorTwilight == null || TRAPPIST1_SCENE.viewer.cameraFovDeg !== 50) throw Error('Check TRAPPIST-1 material/pose settings')
document.body.dataset.profile=JSON.stringify({color:primaryLight.color,intensity:primaryLight.intensity,ambient:viewer.ambientLightIntensity,highDetail,nightAlbedo,terminatorTwilight})`,
    )
    ts = anchor(ts, "color: '#ffffff',", "color: '#ffffff', highDetail, nightAlbedo, terminatorTwilight,")
    if (tint !== '#ffffff')
      ts = anchor(ts, "texture: texture('albedo'),", `texture: { ...texture('albedo')!, color: '${tint}' },`)
    ts = anchor(
      ts,
      'renderer.render(scene, camera)',
      `body?.update?.({sunDirWorld:light.position.clone().normalize(),etSec:0})
  renderer.render(scene, camera)`,
    )
  } else {
    if (surface === 'd') ts = anchor(ts, "color: '#ffffff',", "color: '#ffffff', highDetail: true,")
    ts = anchor(
      ts,
      'const { primaryLight, viewer } = SOL_SCENE',
      `const { primaryLight, viewer } = SOL_SCENE
document.body.dataset.profile=JSON.stringify({color:primaryLight.color,intensity:primaryLight.intensity,ambient:viewer.ambientLightIntensity,highDetail:${surface === 'd'}})`,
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

await mkdir(out, { recursive: true })
const dir = await mkdtemp(join(out, '.scene-preview-'))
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
      if (fixed.size) {
        const fixedStar = page.locator('#fixed-star')
        if ((await fixedStar.isChecked()) !== fixed.has(name)) await fixedStar.dispatchEvent('click')
      }
      if (views.includes('focus')) {
        const focus = page.locator('#focus')
        if ((await focus.isChecked()) !== (name === 'focus')) await focus.dispatchEvent('click')
      }
      await page.locator('#reset').dispatchEvent('click')
      // The native range input canonicalizes long float strings. Playwright
      // checks for the exact string round trip, even when step is "any".
      await page.locator('#phase').fill(String(Number(angle.toFixed(6))), { force: true })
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
      const height = ['junction', 'notch', 'wedge', 'bronze'].includes(name) ? Math.round((size * 2) / 3) : size
      const png =
        margin || height !== size
          ? await page.screenshot({
              clip: { x: margin, y: margin + Math.floor((size - height) / 2), width: size, height },
            })
          : await canvas.screenshot()
      await check()
      const measured = JSON.parse(await body.getAttribute('data-measurement'))
      const { position, mapWidth, mapHeight, maxTextureSize, segments, sun } = measured
      if (measured.tint !== tint) throw Error('Incorrect texture tint applied')
      Object.assign(capture, { mapWidth, mapHeight, maxTextureSize, segments })
      if (capture.profile.highDetail && segments !== 96) throw Error('High detail geometry missing')
      if (!mapWidth || mapWidth > maxTextureSize) throw Error('Could not verify textures at native resolution')
      const r = Math.PI / 180
      const axis = [Math.cos(lon * r) * Math.cos(lat * r), Math.sin(lon * r) * Math.cos(lat * r), Math.sin(lat * r)]
      const axisError = Math.hypot(...axis.map((v, i) => v - position[i] / distance))
      if (fixed.has(name) || (surface === 'd' && ['matched', 'quarter', 'grazing'].includes(name))) {
        if (Math.hypot(sun[0] - Math.sin(phase * r), sun[1] + Math.cos(phase * r), sun[2]) > 0.00001)
          throw Error('Fixed star moved for ' + name)
      }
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
        sun,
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
