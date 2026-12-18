import { createRequire } from 'node:module'
import { spawn } from 'node:child_process'
import { once } from 'node:events'
import { copyFile, mkdtemp, rename, rm, writeFile } from 'node:fs/promises'
import { tmpdir } from 'node:os'
import { join } from 'node:path'
import { createInterface } from 'node:readline'
import { expect, test } from '@playwright/test'

// Both CLI modes share the Vite dependency cache.
test.describe.configure({ mode: 'default' })
test.use({ launchOptions: { args: ['--use-angle=swiftshader', '--enable-unsafe-swiftshader'] } })

test('planet preview retains the view and frozen bake through failed and atomic writes', async ({ page }) => {
  const directory = await mkdtemp(join(tmpdir(), 'orrery-preview-'))
  const albedo = join(directory, 'color.png')
  const normal = join(directory, 'normal.png')
  const maps = 'public/static/textures/planets/'
  await Promise.all([copyFile(maps + 'mars.png', albedo), copyFile(maps + 'mars-mola-normal-2k.png', normal)])
  await inPreview(directory, ['--albedo', albedo, '--normal', normal], async (url) => {
    await page.goto(url)
    const body = page.locator('body')
    const canvas = page.locator('canvas')
    await expect(body).toHaveAttribute('data-state', 'ready')
    await expect(page.locator('dl')).toContainText('color.png')
    expect((await page.request.get(new URL('/maps/unlisted', url).href)).status()).toBe(404)
    await page.locator('#phase').fill('80')
    await page.mouse.move(350, 300)
    await page.mouse.down()
    await page.mouse.move(530, 360, { steps: 5 })
    await page.mouse.up()
    await page.getByText('Freeze reference').click()
    const before = await canvas.screenshot()
    await page.getByLabel('Normal map').uncheck()
    expect((await canvas.screenshot()).equals(before)).toBe(false)
    await page.getByLabel('Normal map').check()

    await writeFile(normal, 'interrupted bake')
    await expect(body).toHaveAttribute('data-state', 'error')
    await expect(page.locator('#error')).toContainText('normal.png')
    expect((await canvas.screenshot()).equals(before)).toBe(true)

    const replacement = join(directory, 'next.png')
    await copyFile(maps + 'mars-mola-normal-2k.png', replacement)
    await rename(replacement, normal)
    await expect(body).toHaveAttribute('data-state', 'ready')
    expect((await canvas.screenshot()).equals(before)).toBe(true)
    const revision = await body.getAttribute('data-revision')
    await copyFile(maps + 'earth.png', albedo)
    await expect(body).not.toHaveAttribute('data-revision', revision!)
    await expect(page.locator('#phase')).toHaveValue('80')
    expect((await canvas.screenshot()).equals(before)).toBe(false)
    await page.getByLabel('Show reference').check()
    expect((await canvas.screenshot()).equals(before)).toBe(true)
    await page.getByText('Release reference').click()
    await expect(page.getByLabel('Show reference')).toBeDisabled()
    await page.getByText('Reset view').click()
    await expect(page.locator('#phase')).toHaveValue('65')
  })
})

test('body preview pins lighting and layers across coherent cloud map revisions', async ({ page }) => {
  const directory = await mkdtemp(join(tmpdir(), 'orrery-cloud-preview-'))
  const albedo = join(directory, 'color.png')
  const optics = join(directory, 'optics.png')
  const wake = join(directory, 'wake.png')
  const maps = 'public/static/textures/planets/'
  // Small 2:1 fixtures exercise texture transfer independently of any external artwork.
  await Promise.all([
    copyFile(maps + 'jupiter.png', albedo),
    copyFile(maps + 'saturn.png', optics),
    copyFile(maps + 'jupiter.png', wake),
  ])
  await inPreview(
    directory,
    ['--body', 'JUPITER', '--albedo', albedo, '--optics', optics, '--wake', wake, '--display', 'calibrated'],
    async (url) => {
      await page.setViewportSize({ width: 840, height: 520 })
      await page.goto(url)
      const body = page.locator('body')
      const canvas = page.locator('canvas')
      await expect(body).toHaveAttribute('data-state', 'ready')
      const view = await page.evaluate(() => {
        const api = (
          window as unknown as { planetPreview: { setView: (args: object) => { light: number[]; radius: number } } }
        ).planetPreview
        return api.setView({ longitude: 0, latitude: 0, phase: -75, etSec: -271.5 })
      })
      expect(view.light[1]).toBeCloseTo(-Math.sin((75 * Math.PI) / 180))
      expect(view.radius).toBeCloseTo(71492 / 69911)
      await page.getByText('Freeze reference').click()
      const before = await canvas.screenshot()
      await page.getByLabel('Layer', { exact: true }).selectOption('haze')
      expect((await canvas.screenshot()).equals(before)).toBe(false)
      await page.getByLabel('Layer', { exact: true }).selectOption('all')
      expect((await canvas.screenshot()).equals(before)).toBe(true)
      await copyFile(maps + 'saturn.png', albedo)
      await copyFile(maps + 'jupiter.png', optics)
      await writeFile(wake, 'incomplete')
      await expect(body).toHaveAttribute('data-state', 'error')
      expect((await canvas.screenshot()).equals(before)).toBe(true)
      await Promise.all([
        copyFile(maps + 'saturn.png', albedo),
        copyFile(maps + 'jupiter.png', optics),
        copyFile(maps + 'jupiter.png', wake),
      ])
      await expect(body).toHaveAttribute('data-state', 'ready')
      expect((await canvas.screenshot()).equals(before)).toBe(false)
      await page.getByLabel('Show reference').check()
      expect((await canvas.screenshot()).equals(before)).toBe(true)
      await expect(page.getByLabel('ET seconds')).toHaveValue('-271.5')
      await page.getByLabel('Display').selectOption('shipped')
      await expect(body).toHaveAttribute('data-state', 'ready')
    },
  )
})

test('TRAPPIST-1 e preview loads the strait and isolates both cloud layers at a fixed camera', async ({ page }) => {
  const directory = await mkdtemp(join(tmpdir(), 'orrery-breakwater-'))
  await inPreview(directory, ['--body', 'e', '--phase', '52'], async (url) => {
    const maps = new Set<string>()
    page.on('response', (response) => {
      const file = new URL(response.url()).pathname.split('/').pop()!
      if (response.ok() && file.startsWith('trappist-1e-')) maps.add(file)
    })
    await page.setViewportSize({ width: 790, height: 520 })
    await page.goto(url)
    await expect(page.locator('body')).toHaveAttribute('data-state', 'ready', { timeout: 25_000 })
    await expect(page.getByRole('heading', { name: 'TRAPPIST-1 e' })).toBeVisible()
    expect(maps.size).toBe(14)
    for (const field of ['high', 'low', 'strait-high', 'strait-low', 'strait-water']) {
      expect(maps.has(`trappist-1e-${field}.png`)).toBe(true)
    }
    const canvas = page.locator('canvas')
    const layer = page.getByLabel('Layer', { exact: true })
    const full = await canvas.screenshot()
    await layer.selectOption('upper')
    const upper = await canvas.screenshot()
    expect(upper.equals(full)).toBe(false)
    await layer.selectOption('lower')
    const lower = await canvas.screenshot()
    expect(lower.equals(full)).toBe(false)
    expect(lower.equals(upper)).toBe(false)
    await layer.selectOption('clear')
    const clear = await canvas.screenshot()
    expect(clear.equals(lower)).toBe(false)
    await page.getByLabel('Display').selectOption('neutral')
    expect((await canvas.screenshot()).equals(clear)).toBe(false)
    await page.getByText('Reset view').click()
    expect((await canvas.screenshot()).equals(full)).toBe(true)

    await page.route('**/trappist-1e-strait-low.png', (route) => route.abort())
    await page.reload()
    await expect(page.locator('body')).toHaveAttribute('data-state', 'error', { timeout: 25_000 })
    await expect(page.locator('#error')).toContainText('maps of the strait')
  })
})

test('Saturn composes the ring plane with the globe and filters by viewing angle', async ({ page }) => {
  const directory = await mkdtemp(join(tmpdir(), 'orrery-saturn-beam-'))
  const table = join(directory, 'beam.png')
  const { PNG } = createRequire(import.meta.url)('pngjs')
  // Uniform normal depth. Each radial level has the same analytic transmission.
  const beam = new PNG({ width: 256, height: 68 })
  for (let y = 0; y < beam.height; y++) {
    const row = y % 34
    const depth = 0.24 / Math.max(1e-5, (row / 31) ** 4)
    const t = Math.exp(-depth)
    for (let x = 0; x < beam.width; x++) {
      const pixel =
        row < 32
          ? [Math.round(255 * t), Math.round(255 * Math.E * depth * t), 128]
          : row === 32
            ? [230, 225, 215]
            : [160, 0, 0]
      beam.data.set([...pixel, 255], 4 * (y * beam.width + x))
    }
  }
  await writeFile(table, PNG.sync.write(beam))
  const maps = 'public/static/textures/planets/'
  const args = ['--body', 'SATURN', '--albedo', maps + 'saturn.png', '--optics', maps + 'jupiter.png', '--beam', table]
  await inPreview(directory, args, async (url) => {
    await page.setViewportSize({ width: 800, height: 500 })
    await page.goto(url + '?view=review')
    await expect(page.locator('body')).toHaveAttribute('data-state', 'ready', { timeout: 25000 })
    const frame = async (layer: string, latitude: number) => {
      const encoded = await page.evaluate(
        ({ layer, latitude }) => {
          ;(window as unknown as { planetPreview: { setView: (v: object) => void } }).planetPreview.setView({
            layer,
            latitude,
            longitude: 0,
            distance: 50,
            fov: 4,
            sunLongitude: 40,
            sunLatitude: 20,
            display: 'calibrated',
          })
          return document.querySelector('canvas')!.toDataURL().split(',')[1]
        },
        { layer, latitude },
      )
      const { data, width } = PNG.sync.read(Buffer.from(encoded, 'base64'))
      return (x: number, y: number) => data[4 * (y * width + x) + 1] as number
    }
    // At x=640 the ray meets the plane at 1.68 equatorial radii.
    for (const angle of [10, 30, -30, 60]) {
      const fraction = Math.exp(-0.24 / Math.sin((Math.abs(angle) * Math.PI) / 180))
      const green = 255 * (1.055 * fraction ** (1 / 2.4) - 0.055)
      expect(Math.abs((await frame('transmission', angle))(640, 250) - green)).toBeLessThan(3)
    }
    const lit = await frame('all', 30)
    expect(lit(400, 250)).toBeGreaterThan(90)
    expect(lit(640, 250)).toBeGreaterThan((await frame('all', -30))(640, 250))
    expect((await frame('all', 0))(640, 250)).toBe(0)
  })
})

test('Saturn preserves the translucent C ring, dense B, Cassini Division and both faces', async ({ page }) => {
  test.setTimeout(90000)
  const directory = await mkdtemp(join(tmpdir(), 'orrery-saturn-'))
  const { PNG } = createRequire(import.meta.url)('pngjs')
  await inPreview(directory, ['--body', 'SATURN', '--level', 'full'], async (url) => {
    const errors: string[] = []
    page.on('pageerror', (err) => errors.push(String(err)))
    page.on('console', (m) => {
      if (m.type() === 'error') errors.push(m.text())
    })
    await page.setViewportSize({ width: 960, height: 560 })
    await page.goto(url + '?view=review')
    await expect(page.locator('body')).toHaveAttribute('data-state', 'ready', { timeout: 25000 })
    const frame = async (layer: string, latitude = 26) => {
      const encoded = await page.evaluate(
        ({ layer, latitude }) => {
          const preview = (window as unknown as { planetPreview: { setView: (v: object) => void } }).planetPreview
          preview.setView({
            layer,
            latitude,
            longitude: 14,
            distance: 16,
            sunLongitude: 58.40893944,
            sunLatitude: 24.5,
            fov: 10.5247908,
            display: 'calibrated',
          })
          return document.querySelector('canvas')!.toDataURL().split(',')[1]
        },
        { layer, latitude },
      )
      const { width, height, data } = PNG.sync.read(Buffer.from(encoded, 'base64'))
      expect([width, height]).toEqual([960, 560])
      const f = 280 / Math.tan((10.5247908 * Math.PI) / 360)
      // Equatorial cuts through the plane at the projected minor axis origin.
      return (km: number, span = 2) => {
        let total = 0
        const i = 480 + Math.floor(((km / 60268) * f) / 16)
        for (let x = i - span; x <= i + span; x++) total += data[4 * (280 * width + x) + 1]
        return total / (2 * span + 1)
      }
    }
    const t = await frame('transmission')
    expect(t(82500)).toBeGreaterThan(155)
    expect(t(82500)).toBeLessThan(252)
    expect(t(108000)).toBeLessThan(80)
    expect(t(119800)).toBeGreaterThan(155)
    const actual = await frame('all')
    expect(actual(0)).toBeGreaterThan(110)
    expect(actual(108000)).toBeGreaterThan(actual(82500))
    const other = await frame('all', -26)
    expect(other(108000)).toBeLessThan(actual(108000) - 30)
    const plane = await frame('all', 0)
    expect(plane(108000)).toBe(0)
    expect((await frame('all'))(108000)).toBe(actual(108000))
    expect(errors).toEqual([])
  })
})

async function inPreview(directory: string, args: string[], run: (url: string) => Promise<void>) {
  const server = spawn(process.execPath, ['scripts/planet-preview.mjs', '--no-open', ...args], {
    stdio: ['ignore', 'pipe', 'inherit'],
  })
  try {
    const lines = createInterface({ input: server.stdout })
    let url = ''
    for await (const line of lines) {
      if (line.startsWith('Planet preview: http')) {
        url = line.slice('Planet preview: '.length)
        break
      }
    }
    expect(url).toBeTruthy()
    await run(url)
  } finally {
    if (server.exitCode === null && server.signalCode === null) {
      const exit = once(server, 'exit')
      server.kill()
      await exit
    }
    await rm(directory, { recursive: true, force: true })
  }
}
