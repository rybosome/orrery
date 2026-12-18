import { deflateRawSync, inflateRawSync } from 'node:zlib'

import { expect, test } from '@playwright/test'
import { PNG } from 'pngjs'

import { V2_SOL_MARS_VIEW_PAYLOAD } from '../src/snapshot/fixtures/v2SolViews.js'

test.use({ viewport: { width: 1024, height: 680 }, deviceScaleFactor: 1, reducedMotion: 'reduce' })

test('both scenes arrive at the same physical scale with the ruler off', async ({ page }) => {
  test.setTimeout(90000)
  const diameters = []
  for (const scene of ['sol', 'trappist-1']) {
    await page.goto('/' + scene)
    const expand = page.getByRole('button', { name: 'Expand controls' })
    await expect(expand).toBeVisible({ timeout: 25000 })
    await expect(page.locator('.distanceScale')).toBeHidden()
    const canvas = page.locator('.sceneCanvas')
    await expect(canvas).toHaveCSS('filter', 'none')
    const { data, width, height } = PNG.sync.read(await canvas.screenshot())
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

    await expand.click()
    await page.getByRole('tab', { name: 'GUIDES' }).click()
    await expect(page.getByRole('checkbox', { name: 'Scale bar at focus' })).not.toBeChecked()
    await expect(page.getByRole('button', { name: /^(off|rings|grid|\d+ light-(min|h))$/i })).toHaveCount(0)
    await page.getByText('Scale bar at focus').click()
    await expect(page.locator('.distanceCaption')).toContainText('5,000 km')
    const box = await page.locator('.distanceRuler').boundingBox()
    expect(box?.width).toBeCloseTo(height / 6, 0)
  }
  expect(diameters[0]).toBeGreaterThan(3)
  expect(diameters[1] / diameters[0]).toBeGreaterThan(7)
  expect(diameters[1] / diameters[0]).toBeLessThan(14)
})

test('the optional scale bar follows presets and survives a shared view', async ({ page }) => {
  test.setTimeout(90000)
  // This older view predates the scale bar and has sky animation switched off.
  await page.goto(`/sol/s/${V2_SOL_MARS_VIEW_PAYLOAD}`)
  const expand = page.getByRole('button', { name: 'Expand controls' })
  await expand.click({ timeout: 25000 })
  const guides = page.getByRole('tab', { name: 'GUIDES' })
  await guides.click()
  await expect(page.getByRole('combobox', { name: 'Focus' })).toHaveValue('MARS')
  await expect(page.getByRole('checkbox', { name: 'Scale bar at focus' })).not.toBeChecked()
  await page.getByText('Scale bar at focus').click()
  await expect(page.locator('.distanceScale')).toBeVisible()
  await page.getByRole('tab', { name: 'SCALE' }).click()
  await expect(page.getByRole('button', { name: 'Fit system' })).toHaveCount(0)
  await page.getByTitle('Solar scale preset').click()
  await expect(page.locator('.distanceDetails')).toHaveText('Bodies enlarged')
  await expect(page.locator('.distanceCaption')).toContainText('50 M km')
  await page.getByTitle('Planetary scale preset').click()
  await expect(page.locator('.distanceCaption')).toContainText('5,000 km')
  await expect(page.locator('.distanceDetails')).toBeHidden()
  await page.getByRole('tab', { name: 'SYSTEM' }).click()
  await page.getByRole('button', { name: /Create snapshot URL/ }).click()
  await page.goto(await page.locator('.advancedSnapshotUrlValue').innerText())
  await expect(expand).toBeVisible({ timeout: 25000 })
  await expect(page.locator('.distanceScale')).toBeVisible()
  await expand.click()
  await guides.click()
  await expect(page.getByRole('checkbox', { name: 'Scale bar at focus' })).toBeChecked()
  await page.getByText('Scale bar at focus').click()
  await expect(page.locator('.distanceScale')).toBeHidden()
})

test('Solar keeps the exact 800× preset and an off-step scale survives sharing', async ({ page }) => {
  test.setTimeout(90000)
  const share = async () => {
    await page.getByRole('tab', { name: 'SYSTEM' }).click()
    await page.getByRole('button', { name: /Create snapshot URL/ }).click()
    const url = await page.locator('.advancedSnapshotUrlValue').innerText()
    return JSON.parse(inflateRawSync(Buffer.from(url.split('/').at(-1)!, 'base64url')).toString())
  }
  const expand = page.getByRole('button', { name: 'Expand controls' })
  await page.goto('/sol')
  await expand.click({ timeout: 25000 })
  await page.getByRole('tab', { name: 'SCALE' }).click()
  await page.getByTitle('Solar scale preset').click()
  const solar = await share()
  expect(solar.scale.planetScaleMultiplier).toBe(800)
  solar.scale.planetScaleMultiplier = 637.25
  await page.goto('/sol/s/' + deflateRawSync(JSON.stringify(solar)).toString('base64url'))
  await expand.click({ timeout: 25000 })
  const restored = await share()
  expect(restored.scale).toEqual(solar.scale)
  expect(restored.camera.radius).toBeCloseTo(solar.camera.radius, 8)
})

test('giant labels fit the focused disk and its rings on both screen orientations', async ({ page }) => {
  test.setTimeout(90000)
  await page.goto('/sol')
  await page.getByRole('button', { name: 'Expand controls' }).click({ timeout: 25000 })
  await page.getByRole('tab', { name: 'GUIDES' }).click()
  await page.getByText('Labels', { exact: true }).click()
  const focus = page.getByRole('combobox', { name: 'Focus' })
  for (const body of ['Jupiter', 'Saturn', 'Uranus', 'Neptune']) {
    await focus.selectOption(body.toUpperCase())
    const label = page.locator('.labelBox').filter({ hasText: body })
    await expect(label).toBeVisible()
    await page.setViewportSize({ width: 390, height: 844 })
    await expect(label).toBeInViewport({ ratio: 1 })
    await page.setViewportSize({ width: 1024, height: 680 })
    await expect(label).toBeInViewport({ ratio: 1 })
  }
})
