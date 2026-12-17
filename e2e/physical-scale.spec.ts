import { expect, test } from '@playwright/test'
import { PNG } from 'pngjs'

test.use({ viewport: { width: 1024, height: 680 }, deviceScaleFactor: 1, reducedMotion: 'reduce' })

test('the unmodified arrivals show both stars with a common physical ruler', async ({ page }) => {
  test.setTimeout(90000)
  const diameters = []
  for (const scene of ['sol', 'trappist-1']) {
    await page.goto('/' + scene)
    await expect(page.getByRole('button', { name: 'Expand controls' })).toBeVisible({ timeout: 25000 })
    const ruler = page.locator('.distanceRuler')
    await expect(page.locator('.distanceCaption')).toContainText('5,000 km')
    const canvas = page.locator('.sceneCanvas')
    await expect(canvas).toHaveCSS('filter', 'none')
    const { data, width, height } = PNG.sync.read(await canvas.screenshot())
    const box = await ruler.boundingBox()
    expect(box?.width).toBeCloseTo(height / 6, 0)
    // The left third contains the star. Measure the bright disk, excluding its halo.
    let lit = 0
    // Earth's authored orientation places the Sun just below the midline.
    for (let y = Math.floor(height / 4); y < (3 * height) / 4; y++) {
      let run = 0
      for (let x = 0; x < width / 3; x++) {
        const i = 4 * (y * width + x)
        run = data[i] > 235 && data[i + 1] > 220 ? run + 1 : 0
        lit = Math.max(lit, run)
      }
    }
    diameters.push(lit)
  }
  expect(diameters[0]).toBeGreaterThan(3)
  expect(diameters[1] / diameters[0]).toBeGreaterThan(7)
  expect(diameters[1] / diameters[0]).toBeLessThan(14)
})

for (const [scene, count] of [
  ['sol', '0 of 8 planets'],
  ['trappist-1', '7 of 7 planets'],
] as const) {
  test(scene + ' shows planets within a light-minute and shares the physical view', async ({ page }) => {
    test.setTimeout(90000)
    await page.goto('/' + scene)
    const expand = page.getByRole('button', { name: 'Expand controls' })
    await expand.click({ timeout: 25000 })
    await page.getByRole('tab', { name: 'GUIDES' }).click()
    await page.getByRole('button', { name: '1 light-min', exact: true }).click()
    const label = page.locator('.distanceLandmark').filter({ hasText: '1 light-min' })
    await expect(label).toBeVisible()
    await expect(label).toContainText(count)
    await expand.click()
    await page.getByRole('button', { name: 'grid', exact: true }).click()
    await expect(page.locator('.distanceDetails')).toContainText('Grid every')
    await page.getByText('Scale bar at focus').click()
    await expect(page.locator('.distanceScale')).toBeHidden()
    await page.getByRole('tab', { name: 'SCALE' }).click()
    const zoom = page.getByRole('slider', { name: 'Camera distance' })
    await expect(zoom).toHaveAttribute('aria-valuetext', '42.9 M km')
    await page.getByRole('tab', { name: 'SYSTEM' }).click()
    await page.getByRole('button', { name: /Create snapshot URL/ }).click()
    await page.goto(await page.locator('.advancedSnapshotUrlValue').innerText())
    await expect(expand).toBeVisible({ timeout: 25000 })
    await expect(label).toBeVisible()
    await expect(label).toContainText(count)
    await expect(page.locator('.distanceScale')).toBeHidden()
    await expand.click()
    await page.getByRole('tab', { name: 'GUIDES' }).click()
    await expect(page.getByRole('button', { name: 'grid', exact: true })).toHaveAttribute('aria-pressed', 'true')
  })
}
