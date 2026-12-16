import { expect, test } from '@playwright/test'
import { PNG } from 'pngjs'

test.use({
  viewport: { width: 900, height: 650 },
  deviceScaleFactor: 1,
  launchOptions: { args: ['--use-angle=swiftshader', '--enable-unsafe-swiftshader'] },
})

for (const [scene, path, color, preset] of [
  ['Sol', '/', '#ffcc55', 'sun-far'],
  ['TRAPPIST-1', '/trappist-1', '#ffab76', 'sun-close'],
] as const) {
  test(`${scene} keeps the last valid star color while editing`, async ({ page }) => {
    const warnings: string[] = []
    page.on('console', (msg) => {
      if (['warning', 'error'].includes(msg.type()) && /THREE\.|invalid color/i.test(msg.text()))
        warnings.push(msg.text())
    })
    await page.goto(path)
    await page.getByRole('button', { name: 'Expand controls' }).click({ timeout: 25000 })
    await page.getByRole('tab', { name: 'RENDERING', exact: true }).click()
    const hex = page.getByRole('textbox', { name: /emissive hex/ })
    const picker = page.locator('input[type=color][aria-label$="emissive color"]')
    await expect(hex).toHaveValue(color)
    await hex.fill(' #AbC ')
    await hex.press('Enter')
    await expect(picker).toHaveValue('#aabbcc')
    await hex.fill('#1234')
    await expect(picker).toHaveValue('#aabbcc')
    await hex.fill('garbage')
    await hex.blur()
    await expect(hex).toHaveValue('#aabbcc')
    await hex.fill('#00BBeE')
    await expect(picker).toHaveValue('#00bbee')
    await page.getByTitle('Reset rendering settings').click()
    await expect(hex).toHaveValue(color)
    expect(warnings).toEqual([])
  })

  for (const mode of ['off', 'wholeFrame', 'sunIsolated']) {
    test(`${scene} star halo with ${mode}`, async ({ page }) => {
      await page.goto(`${path}?e2e=1&sunPostprocessMode=${mode}`)
      await page.waitForFunction(
        () => window.__tspice_viewer__e2e?.setCameraPreset != null && !window.__tspice_viewer__pending_texture_loads,
      )
      await page.evaluate((p) => window.__tspice_viewer__e2e?.setCameraPreset?.(p), preset)
      const canvas = page.locator('canvas.sceneCanvas')
      // Both presets give a disk about 55 px across. Check the glow outside
      // the limb on consecutive frames to catch stale composer buffers.
      for (let frame = 0; frame < 2; frame++) {
        await page.evaluate(() => window.__tspice_viewer__e2e?.renderNTimes?.(1))
        const { data, width, height } = PNG.sync.read(await canvas.screenshot())
        const red = (offset: number) => data[4 * (Math.floor(height / 2) * width + Math.floor(width / 2) + offset)]
        expect(red(0)).toBeGreaterThan(200)
        const halo = red(34) - red(150)
        if (mode === 'off') expect(halo).toBeLessThan(10)
        else expect(halo).toBeGreaterThan(25)
      }
    })
  }
}

test('star passes release their textures on the same WebGL renderer', async ({ page }) => {
  await page.route('/test-renderer', (route) => route.fulfill({ contentType: 'text/html', body: '<!doctype html>' }))
  await page.goto('/test-renderer')
  const counts = await page.evaluate(async () => {
    const { measureTextures } = await import('/e2e/starTextureProbe.ts')
    return measureTextures()
  })
  expect(counts.active).toBeGreaterThan(counts.before)
  expect(counts.released).toEqual(Array(6).fill(counts.before))
})
