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
