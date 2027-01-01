import { constants, existsSync, watch } from 'node:fs'
import { mkdir, open, readFile, realpath, writeFile } from 'node:fs/promises'
import { basename, dirname, join, resolve } from 'node:path'
import { parseArgs } from 'node:util'
import { createServer, loadEnv } from 'vite'

const string = { type: 'string' }
const { values } = parseArgs({
  options: {
    body: string,
    optics: string,
    wake: string,
    beam: string,
    'color-scale': string,
    level: string,
    display: string,
    layer: string,
    et: string,
    port: string,
    albedo: string,
    normal: string,
    'roughness-map': string,
    'normal-scale': string,
    roughness: string,
    phase: string,
    capture: string,
    'no-open': { type: 'boolean' },
    help: { type: 'boolean' },
  },
})

const body = values.body?.trim().toUpperCase()
const pagePath = body ? '/src/planet-preview/body.html' : '/src/planet-preview/index.html'

if (values.help) {
  console.log(`pnpm planet:preview --albedo FILE [--normal FILE] [--roughness-map FILE]
  [--normal-scale 0.25] [--roughness 0.9] [--phase 65] [--no-open | --capture DIR]
pnpm planet:preview --body VENUS [--albedo WEATHER.png --optics OPTICS.png] [--level preview|full]
  [--et 535760153.36768335] [--layer direct|indirect|transmission|ringShadow|haze|intrinsic]
pnpm planet:preview --body NEPTUNE [--level preview|medium|full] [--albedo FILE --optics FILE]
pnpm planet:preview --body URANUS [--level preview|medium|full]
  [--et 315576066.2] [--layer all|clear|rings|ringShadow]
pnpm planet:preview --body SATURN [--albedo FILE --optics FILE --beam FILE]
  [--layer atmosphere|reflection|transmission|through|ringShadow|planetShadow|indirect|direct|rings]
pnpm planet:preview --body JUPITER [--albedo FILE --optics FILE] [--wake FILE] [--color-scale 1.2]
  [--level full|medium|preview] [--display shipped|calibrated] [--et 0] [--phase 40]
  [--layer all|deep|upper|haze|clear|intrinsic|coverage|opticalDepth]
pnpm planet:preview --body e --phase 52 [--display shipped|calibrated|neutral]
  [--layer all|upper|lower|cloudless|clear|noGlint|noShadows|intrinsic|water]
  [--port N] [--no-open | --capture DIR]`)
  process.exit(0)
}

function numeric(key, fallback, max, min = 0) {
  if (values[key] === undefined) return fallback
  const value = Number(values[key])
  if (!values[key].trim() || !Number.isFinite(value) || value < min || value > max)
    throw new Error(`Invalid --${key}: ${values[key]}`)
  return value
}

// Never follow a replacement symlink or block on a pipe during a rebake.
async function openImage(path) {
  const file = await open(path, constants.O_RDONLY | constants.O_NOFOLLOW | constants.O_NONBLOCK)
  try {
    if (!(await file.stat()).isFile()) throw new Error(`Expected a file: ${path}`)
    return file
  } catch (error) {
    await file.close()
    throw error
  }
}

async function capture(url, directory) {
  const { chromium } = await import('@playwright/test')
  const browser = await chromium.launch({ args: ['--use-angle=swiftshader', '--enable-unsafe-swiftshader'] })
  try {
    const page = await browser.newPage({ viewport: { width: 1024, height: 1024 } })
    page.on('pageerror', (error) => console.error(error))
    page.on('console', (msg) => {
      if (msg.type() === 'error') console.error(msg.text())
    })
    await mkdir(directory, { recursive: true })
    for (const view of ['full', 'grazing', 'far', 'detail']) {
      await page.goto(url + '?view=' + view)
      await page.locator('body[data-state="ready"],body[data-state="error"]').waitFor()
      const error = await page.locator('#error').textContent()
      if (error) throw new Error(error)
      if (view === 'full') {
        const warning = await page.locator('#warning').textContent()
        if (warning) console.warn(warning)
      }
      const path = join(directory, view + '.png')
      await writeFile(path, await page.locator('canvas').screenshot(), { flag: 'wx' })
      console.log(path)
    }
  } finally {
    await browser.close()
  }
}

async function main() {
  if (!body && !values.albedo) throw new Error('Supply --albedo FILE or --body ID. See --help for options.')
  const port = numeric('port', undefined, 65535, 1)
  if (port && !Number.isInteger(port)) throw new Error('Expected integer port')
  const level = values.level ?? 'full'
  if (!['preview', 'medium', 'full'].includes(level)) throw new Error('Invalid --level')
  if (body) {
    if (values.normal || values['roughness-map'] || values.roughness || values['normal-scale'])
      throw new Error('Surface overrides require the standalone --albedo preview')
    if (Boolean(values.albedo) !== Boolean(values.optics)) throw new Error('Supply both --albedo and --optics')
    if (body === 'VENUS' && (level === 'medium' || values.wake || values['color-scale']))
      throw new Error('Venus uses paired linear fields at preview or full resolution')
    if (body === 'URANUS' && (values.optics || values['color-scale']))
      throw new Error('Uranus uses a single weather map. Use --level preview, medium or full.')
    if (body === 'E' && (values.optics || values.level || values['color-scale']))
      throw new Error('TRAPPIST-1 e uses the complete set of shipped surface and cloud maps')
    if (!values.albedo && body === 'JUPITER') {
      const dir = loadEnv('development', process.cwd(), 'ORRERY_').ORRERY_JUPITER_DIR
      if (dir) {
        values.albedo = join(dir, level, 'color.jpg')
        const manifest = join(dir, 'manifest.json')
        const hashes = existsSync(manifest) ? JSON.parse(await readFile(manifest, 'utf8')).hashes : undefined
        const png = join(dir, level, 'optics.png')
        const jpeg = join(dir, level, 'optics.jpg')
        values.optics = hashes?.[level + '/optics.jpg'] || (!existsSync(png) && existsSync(jpeg)) ? jpeg : png
        const wake = join(dir, level, 'wake.jpg')
        if (hashes ? hashes[level + '/wake.jpg'] : existsSync(wake)) values.wake ??= wake
      }
    }
    if (values.beam && (body !== 'SATURN' || !values.optics || values.wake || !/\.png$/i.test(values.beam)))
      throw new Error('Use --beam with a Saturn color and optics pair and a lossless angular PNG table')
    if (values.wake && !values.optics) throw new Error('--wake requires a color and optics pair')
  } else if (
    values.beam ||
    values.wake ||
    values.optics ||
    values.level ||
    values.layer ||
    values.display ||
    values.et ||
    values['color-scale']
  ) {
    throw new Error('Use --body ID for cloud optics and display controls')
  }
  if (values.capture === '') throw new Error('Supply a capture directory.')
  const config = {
    body,
    level,
    display: values.display ?? 'shipped',
    layer: values.layer ?? 'all',
    colorScale: numeric('color-scale', undefined, Infinity, Number.MIN_VALUE),
    etSec: numeric('et', body === 'VENUS' ? 535760153.36768335 : 0, Infinity, -Infinity),
    phase: numeric('phase', body ? 40 : 65, 180, body ? -180 : 0),
    roughness: numeric('roughness', 0.9, 1),
    normalScale: numeric('normal-scale', 0.25, Infinity),
    files: {},
  }
  const maps = new Map()
  for (const key of ['albedo', 'normal', 'roughness-map', 'optics', 'wake', 'beam']) {
    if (values[key] === undefined) continue
    const input = resolve(values[key])
    if (!/\.(png|jpe?g)$/i.test(input)) throw new Error(`Expected PNG or JPEG: ${input}`)
    const path = await realpath(input)
    await (await openImage(path)).close()
    maps.set('/maps/' + key, { path, type: /\.png$/i.test(input) ? 'image/png' : 'image/jpeg' })
    config.files[key] = basename(input)
  }

  const server = await createServer({
    configFile: false,
    publicDir: body ? 'public' : false,
    appType: 'mpa',
    cacheDir: 'node_modules/.vite-planet-preview',
    optimizeDeps: { entries: [pagePath.slice(1)] },
    server: {
      port,
      strictPort: !!port,
      host: '127.0.0.1',
      cors: false,
      watch: null,
      open: !values.capture && !values['no-open'] && pagePath,
    },
    plugins: [
      {
        name: 'planet-preview',
        configureServer(vite) {
          vite.middlewares.use(async (req, res, next) => {
            const route = req.url.split('?')[0]
            if (!route.startsWith('/maps/')) return next()
            res.setHeader('Cache-Control', 'no-store')
            if (route === '/maps/config') {
              res.setHeader('Content-Type', 'application/json')
              return res.end(JSON.stringify(config))
            }
            const image = maps.get(route)
            if (!image) return res.writeHead(404).end()
            try {
              const file = await openImage(image.path)
              res.setHeader('Content-Type', image.type)
              const stream = file.createReadStream()
              res.on('close', () => stream.destroy())
              stream.on('error', () => res.destroy()).pipe(res)
            } catch {
              res.writeHead(404).end()
            }
          })
        },
      },
    ],
  })
  const watchers = []
  let timer
  let revision = 0
  server.httpServer.on('close', () => {
    clearTimeout(timer)
    for (const watcher of watchers) watcher.close()
  })
  try {
    if (!values.capture) {
      const paths = new Set([...maps.values()].map((image) => image.path))
      const changed = new Set()
      for (const dir of new Set([...paths].map(dirname))) {
        watchers.push(
          watch(dir, (_, name) => {
            if (name && !paths.has(join(dir, name))) return
            if (name) changed.add(join(dir, name))
            // Hold a new giant revision until all filenames have changed.
            if (values.optics && name && changed.size < paths.size) return
            clearTimeout(timer)
            timer = setTimeout(() => {
              changed.clear()
              server.ws.send('planet:reload', ++revision)
            }, 180)
          }),
        )
      }
    }
    await server.listen()
    const url = new URL(pagePath, server.resolvedUrls.local[0]).href
    console.log('Planet preview:', url)
    if (!values.capture) return
    await capture(url, values.capture)
  } catch (error) {
    await server.close()
    throw error
  }
  await server.close()
}

main().catch((error) => {
  console.error('Planet preview:', error.message)
  process.exitCode = 1
})
