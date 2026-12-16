import { constants, watch } from 'node:fs'
import { mkdir, open, realpath, writeFile } from 'node:fs/promises'
import { basename, dirname, join, resolve } from 'node:path'
import { parseArgs } from 'node:util'
import { createServer } from 'vite'

const pagePath = '/src/planet-preview/index.html'
const string = { type: 'string' }
const { values } = parseArgs({
  options: {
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

if (values.help) {
  console.log(`pnpm planet:preview --albedo FILE [--normal FILE] [--roughness-map FILE]
  [--normal-scale 0.25] [--roughness 0.9] [--phase 65] [--no-open | --capture DIR]`)
  process.exit(0)
}

function numeric(key, fallback, max) {
  if (values[key] === undefined) return fallback
  const value = Number(values[key])
  if (!values[key].trim() || !Number.isFinite(value) || value < 0 || value > max)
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
  if (!values.albedo) throw new Error('Supply --albedo FILE. See --help for options.')
  if (values.capture === '') throw new Error('Supply a capture directory.')
  const config = {
    phase: numeric('phase', 65, 180),
    roughness: numeric('roughness', 0.9, 1),
    normalScale: numeric('normal-scale', 0.25, Infinity),
    files: {},
  }
  const maps = new Map()
  for (const key of ['albedo', 'normal', 'roughness-map']) {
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
    publicDir: false,
    appType: 'mpa',
    cacheDir: 'node_modules/.vite-planet-preview',
    optimizeDeps: { entries: [pagePath.slice(1)] },
    server: { host: '127.0.0.1', cors: false, watch: null, open: !values.capture && !values['no-open'] && pagePath },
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
      for (const dir of new Set([...paths].map(dirname))) {
        watchers.push(
          watch(dir, (_, name) => {
            if (name && !paths.has(join(dir, name))) return
            clearTimeout(timer)
            timer = setTimeout(() => server.ws.send('planet:reload', ++revision), 180)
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
