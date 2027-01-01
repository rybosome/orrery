import { expect, test } from '@playwright/test'

import { decodeSnapshotDocument } from '../src/snapshot/sceneSnapshotCodec.js'
import type { SceneSnapshotV2 } from '../src/snapshot/sceneSnapshotV2.js'

test('Sol defers Jupiter detail until focus and restores its weather view', async ({ page }) => {
  // Keep the ordinary viewer's adaptive uploads enabled across both scene loads.
  test.setTimeout(120_000)
  await page.setViewportSize({ width: 1040, height: 800 })
  const prefix = '/static/textures/planets/jupiter-2019/'
  const requested = new Set<string>()
  const loaded = new Set<string>()
  page.on('request', (request) => {
    const path = new URL(request.url()).pathname
    if (path.startsWith(prefix)) requested.add(path.slice(prefix.length))
  })
  page.on('response', (response) => {
    const path = new URL(response.url()).pathname
    if (path.startsWith(prefix) && (response.ok() || response.status() === 304)) loaded.add(path.slice(prefix.length))
  })
  const expand = page.getByRole('button', { name: 'Expand controls' })
  const tab = (name: string) => page.getByRole('tab', { name, exact: true }).click()
  const focus = page.getByRole('combobox', { name: 'Focus' })
  const share = async () => {
    await tab('SYSTEM')
    await page.getByRole('button', { name: /Create snapshot URL/ }).click()
    const link = await page.locator('.advancedSnapshotUrlValue').innerText()
    const decoded = decodeSnapshotDocument(new URL(link).pathname.split('/').pop()!)
    if (!decoded.ok) throw new Error(decoded.error.message)
    return { link, doc: decoded.document as SceneSnapshotV2 }
  }

  await page.goto('/sol')
  await expand.click({ timeout: 25_000 })
  await tab('GUIDES')
  await expect(focus).toHaveValue('EARTH')
  const preview = ['preview/color.jpg', 'preview/optics.jpg']
  await expect.poll(() => [...loaded].sort()).toEqual(preview)
  expect([...requested].sort()).toEqual(preview)

  await focus.selectOption('JUPITER')
  const constrained = await page.evaluate(
    () => ((navigator as Navigator & { deviceMemory?: number }).deviceMemory ?? Infinity) <= 2,
  )
  const colors = constrained ? ['medium/color.jpg'] : ['full/color.jpg', 'full/wake.jpg']
  const detail = ['medium/optics.jpg', ...colors]
  await expect.poll(() => detail.filter((path) => !loaded.has(path)), { timeout: 25_000 }).toEqual([])

  // DE432s supplies the system state (5), while physical properties use Jupiter (599).
  await page.getByRole('button', { name: 'Inspect', exact: true }).click()
  const panel = page.getByRole('complementary', { name: 'Jupiter' })
  await expect(panel).toContainText('Distance from Sun')
  await panel.getByRole('button', { name: 'Show advanced info' }).click()
  await expect(panel).toContainText('H2, He')
  await expect(panel).not.toContainText('June 2019')
  await expect(panel.getByRole('button', { name: /Research & art|Field guide/ })).toHaveCount(0)
  await page.getByRole('button', { name: 'Orrery help' }).click()
  const help = page.getByRole('dialog', { name: 'Orrery Help' })
  await help.getByText('Sources & credits', { exact: true }).click()
  await help.getByText('Jupiter · June 2019 weather').click()
  await expect(help.getByText(/The cloud pattern does not evolve/)).toBeVisible()
  await expect(help.getByRole('link', { name: /OPAL/ })).toHaveAttribute('href', 'https://doi.org/10.17909/T9G593')
  await help.getByRole('button', { name: 'Close help' }).click()

  await tab('TIME')
  await page.getByTitle('Step forward 60s').click()
  const { link, doc } = await share()
  expect(doc.player.etSec).toBe(60)
  expect(doc.focusBodyId).toBe('JUPITER')
  expect(new URL(link).pathname).toMatch(/^\/sol\/s\/[A-Za-z0-9_-]+$/)

  loaded.clear()
  await page.goto(link)
  await expand.click({ timeout: 25_000 })
  await tab('GUIDES')
  await expect(focus).toHaveValue('JUPITER')
  await expect.poll(() => detail.filter((path) => !loaded.has(path)), { timeout: 25_000 }).toEqual([])
  const restored = await share()
  expect(restored.doc.camera).toEqual(doc.camera)
  expect(restored.doc.player.etSec).toBe(doc.player.etSec)
})
