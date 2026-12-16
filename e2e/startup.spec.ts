import { expect, test } from '@playwright/test'
import { V2_SOL_MARS_VIEW_PAYLOAD } from '../src/snapshot/fixtures/v2SolViews.js'

for (const [path, target, other] of [
  ['/sol', 'earth.png', 'mercury.jpg'],
  [`/sol/s/${V2_SOL_MARS_VIEW_PAYLOAD}`, 'mars-viking-colorized-4k.jpg', 'earth.png'],
]) {
  test(`downloads ${target} alongside kernels and opens without waiting for ${other}`, async ({ page }) => {
    let resumeKernel!: () => void
    let resumeOther!: () => void
    const kernelGate = new Promise<void>((resolve) => {
      resumeKernel = resolve
    })
    const otherGate = new Promise<void>((resolve) => {
      resumeOther = resolve
    })
    let otherStarted = false
    await page.route('**/de432s.bsp', async (route) => {
      await kernelGate
      await route.continue()
    })
    await page.route('**/' + other, async (route) => {
      otherStarted = true
      await otherGate
      await route.continue()
    })
    try {
      const destination = page.waitForResponse('**/' + target)
      const kernel = page.waitForRequest('**/de432s.bsp')
      await page.goto(path, { waitUntil: 'domcontentloaded' })
      await Promise.all([destination, kernel])
      // Even a saved camera may be pointing in the wrong direction until SPICE is ready.
      const canvas = page.locator('.sceneCanvas')
      await expect(canvas).toHaveCSS('filter', /^blur\(/)
      await expect.poll(() => canvas.evaluate((el) => Number(getComputedStyle(el).opacity))).toBeLessThan(0.1)
      expect(otherStarted).toBe(false)
      resumeKernel()
      await expect(page.getByRole('button', { name: 'Expand controls' })).toBeVisible({ timeout: 25000 })
      await expect.poll(() => otherStarted).toBe(true)
      // The view should reach full focus with a background texture still held back.
      await expect(canvas).toHaveCSS('filter', 'none')
      await expect(canvas).toHaveCSS('opacity', '1')
    } finally {
      resumeKernel()
      resumeOther()
    }
  })
}
