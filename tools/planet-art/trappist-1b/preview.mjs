#!/usr/bin/env node
// Reproducible material reviews in the checked-out Orrery viewer.
// Commands are the same WebGL preview and browser used by pnpm planet:preview.
// Drive only its phase slider, normal checkbox, reset button and OrbitControls.
import { spawn } from 'node:child_process'
import { once } from 'node:events'
import { existsSync } from 'node:fs'
import { mkdir, writeFile } from 'node:fs/promises'
import { createRequire } from 'node:module'
import { join, resolve } from 'node:path'
import { createInterface } from 'node:readline'
import { fileURLToPath } from 'node:url'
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
    breach: string,
    detail: string,
  },
})
const standard = values.blender
  ? 'matched,default,full,quarter,grazing,far,north,south,seam,distant,detail,breach'
  : 'matched,default,full,half,grazing,opposite,north,south,seam,distant,detail'
if (values.help) {
  console.log(`node tools/planet-art/trappist-1b/preview.mjs --maps DIR --out DIR [--size 1024] [--normal-scale 0.25]
  [--roughness 0.9] [--phase 55] [--repo /path/to/orrery]
  [--views ${standard}] [--custom myshot,-90,15,1.15,65]
  [--blender [--radius-km 7119] [--breach=-7,13,950] [--detail=15,12,7000]]

DIR contains albedo.png or albedo.jpg, normal.png or normal.jpg and roughness.png.
Also supports far, unlit-normal (same as matched, normal map off), east, west, seam-detail.
Omit --views to get the standard list or just your --custom views.
Repeat --custom NAME,LONGITUDE,LATITUDE,RADII,PHASE for extra views.
Longitude increases eastward. -90 degrees is the default central meridian.
Matched is a centered capture of a larger canvas, preserving camera distance,
with a disk of 91% frame height. Default and the stock full/grazing/far/detail
are framed as in preview.ts. --phase controls matched/opposite/poles/seam/distant.
--blender aligns full, quarter, grazing, far, poles, east, west and seam with
the 91% globe cameras in blender.py. Distant is 18% and zooms use the same
central ground scale with the preview's native 35 degree field of view.
--breach and --detail take Blender's EAST_OFFSET,LATITUDE,WIDTH_KM, measured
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
const phase = Number(values.phase ?? 55)
const tanHalf = Math.tan((17.5 * Math.PI) / 180)
const radiusKm = Number(values['radius-km'] ?? 7119)
if (!Number.isFinite(radiusKm) || radiusKm <= 0) throw Error('Expected a positive --radius-km')
const frame = values.blender ? [0.91] : []
const polePhase = values.blender ? 58 : phase
if ((values.breach || values.detail) && !values.blender) throw Error('Use --blender for local widths')
const local = (spec, angle) => {
  const parts = spec.split(',').map(Number)
  const [east, lat, width] = parts
  if (parts.length !== 3 || Math.abs(east) > 180 || !(width > 0)) throw Error('Expected EAST,LAT,WIDTH_KM')
  return [((east + 450) % 360) - 180, lat, 1 + width / (2 * radiusKm * tanHalf), angle]
}
const normalScale = Number(values['normal-scale'] ?? 0.25)
const roughness = Number(values.roughness ?? 0.9)
const albedo = ['albedo.png', 'albedo.jpg', 'albedo.jpeg'].map((f) => join(maps, f)).find((f) => existsSync(f))
const normal = existsSync(join(maps, 'normal.png')) ? join(maps, 'normal.png') : join(maps, 'normal.jpg')
const rough = join(maps, 'roughness.png')
if (!albedo || !existsSync(normal) || !existsSync(rough)) throw Error('Missing a surface map in ' + maps)

// [east longitude, latitude, radius in body radii, phase, optional target disk fraction]
const cameras = new Map(
  Object.entries({
    matched: [-90, 0, 4.3, phase, 0.91],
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
    'seam-detail': [-180, 0, 1.32, phase],
    east: [0, 0, 4.3, phase, ...frame],
    west: [-180, 0, 4.3, phase, ...frame],
    distant: [-90, 0, values.blender ? Math.hypot(1, 1 / (tanHalf * 0.18)) : 22, phase],
    detail: values.blender ? local(values.detail ?? '15,12,7000', 62) : [-90, 0, 1.6, 65],
  }),
)
if (values.blender) cameras.set('breach', local(values.breach ?? '-7,13,950', 65))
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
    angle < 0 ||
    angle > 180
  )
    throw Error('Out of range for ' + name)
  if (existsSync(join(out, name + '.png'))) throw Error('Will not overwrite ' + name + '.png in ' + out)
}

const server = spawn(
  process.execPath,
  [
    'scripts/planet-preview.mjs',
    '--no-open',
    '--albedo',
    albedo,
    '--normal',
    normal,
    '--roughness-map',
    rough,
    '--normal-scale',
    String(normalScale),
    '--roughness',
    String(roughness),
    '--phase',
    '65',
  ],
  { cwd: repo, stdio: ['ignore', 'pipe', 'inherit'] },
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
  await mkdir(out, { recursive: true })
  console.log('Orrery', { size, normalScale, roughness, maps })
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
    const png = margin
      ? await page.screenshot({ clip: { x: margin, y: margin, width: size, height: size } })
      : await canvas.screenshot()
    await check()
    const file = join(out, name + '.png')
    await writeFile(file, png, { flag: 'wx' })
    console.log(name, lon, lat, distance, angle, file)
  }
} finally {
  const closing = server.exitCode === null && !server.signalCode ? once(server, 'exit') : undefined
  stop()
  await Promise.all([browser?.close(), closing])
}
