import { expect, test } from '@playwright/test'

import pack from '../custom-kernels/trappist-1/pack.json' with { type: 'json' }

test('TRAPPIST-1 opens in system view and a generated share restores a planet close-up', async ({ page }) => {
  await page.setViewportSize({ width: 900, height: 650 })
  const loaded = new Set<string>()
  page.on('response', (response) => {
    if (response.ok()) loaded.add(new URL(response.url()).pathname)
  })
  await page.goto('/trappist-1')
  await expect(page).toHaveTitle('Orrery | TRAPPIST-1')
  const expand = page.getByRole('button', { name: 'Expand controls' })
  await expect(expand).toBeVisible({ timeout: 25_000 })
  await expand.click()
  await page.getByRole('tab', { name: 'GUIDES', exact: true }).click()
  const focus = page.getByRole('combobox')
  await expect(focus).toHaveValue('star')
  await expect(focus.getByRole('option')).toHaveText([
    'TRAPPIST-1',
    ...'bcdefgh'.split('').map((k) => 'TRAPPIST-1 ' + k),
  ])
  for (const path of pack.kernels) expect(loaded.has('/static/kernels/' + path)).toBe(true)
  for (const name of ['albedo-4k.jpg', 'normal-4k.jpg', 'roughness-4k.png']) {
    expect(loaded.has('/static/textures/planets/trappist-1b-' + name)).toBe(true)
  }
  await page.getByRole('tab', { name: 'ORBITS', exact: true }).click()
  await expect(page.getByRole('checkbox', { name: 'Orbit Paths' })).toBeChecked()
  await page.getByRole('tab', { name: 'SCALE', exact: true }).click()
  await expect(page.getByTitle('Solar scale preset')).toHaveAttribute('aria-pressed', 'true')
  await page.getByTitle('Planetary scale preset').click()
  await page.getByRole('tab', { name: 'TIME', exact: true }).click()
  await page.getByTitle('Step forward 60s').click()
  const time = await page.locator('.playbackTimeValue').last().innerText()
  await page.getByRole('tab', { name: 'SYSTEM', exact: true }).click()
  await page.getByRole('button', { name: /Create snapshot URL/ }).click()
  const link = await page.locator('.advancedSnapshotUrlValue').innerText()
  expect(new URL(link).pathname).toMatch(/^\/trappist-1\/s\/[A-Za-z0-9_-]+$/)

  await page.goto(link)
  await expect(expand).toBeVisible({ timeout: 25_000 })
  await expand.click()
  await page.getByRole('tab', { name: 'GUIDES', exact: true }).click()
  await expect(focus).toHaveValue('e')
  await page.getByRole('tab', { name: 'TIME', exact: true }).click()
  await expect(page.locator('.playbackTimeValue').last()).toHaveText(time)
  await expect(page.getByText('Invalid shared snapshot URL', { exact: false })).toHaveCount(0)
})

test('TRAPPIST-1 e keeps its illuminated hemisphere when focus moves to the host', async ({ page }) => {
  await page.goto('/trappist-1?e2e=1')
  await page.waitForFunction(() => window.__tspice_viewer__rendered_scene)
  const [planet, star] = await page.evaluate(async () => {
    const probe = window.__tspice_viewer__e2e?.sampleBodyLighting
    if (!probe) throw new Error('Missing lighting probe')
    return [await probe('e', 'e'), await probe('e', 'star')]
  })
  expect(planet.lit - planet.dark).toBeGreaterThan(25)
  expect(Math.abs(planet.lit - star.lit)).toBeLessThanOrEqual(3)
  expect(Math.abs(planet.dark - star.dark)).toBeLessThanOrEqual(3)
})
