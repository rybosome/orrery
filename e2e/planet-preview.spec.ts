import { spawn } from 'node:child_process'
import { once } from 'node:events'
import { copyFile, mkdtemp, rename, rm, writeFile } from 'node:fs/promises'
import { tmpdir } from 'node:os'
import { join } from 'node:path'
import { createInterface } from 'node:readline'
import { expect, test } from '@playwright/test'

test.use({ launchOptions: { args: ['--use-angle=swiftshader', '--enable-unsafe-swiftshader'] } })

test('planet preview retains the view and frozen bake through failed and atomic writes', async ({ page }) => {
  const directory = await mkdtemp(join(tmpdir(), 'orrery-preview-'))
  const albedo = join(directory, 'color.png')
  const normal = join(directory, 'normal.png')
  const maps = 'public/static/textures/planets/'
  await Promise.all([copyFile(maps + 'mars.png', albedo), copyFile(maps + 'mars-mola-normal-2k.png', normal)])
  const server = spawn(
    process.execPath,
    ['scripts/planet-preview.mjs', '--no-open', '--albedo', albedo, '--normal', normal],
    { stdio: ['ignore', 'pipe', 'inherit'] },
  )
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
  } finally {
    if (server.exitCode === null && server.signalCode === null) {
      const exit = once(server, 'exit')
      server.kill()
      await exit
    }
    await rm(directory, { recursive: true, force: true })
  }
})
