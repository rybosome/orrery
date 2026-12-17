import { expect, test } from '@playwright/test'

import { decodeSnapshotDocument } from '../src/snapshot/sceneSnapshotCodec.js'
import type { SceneSnapshotV2 } from '../src/snapshot/sceneSnapshotV2.js'

test.use({ reducedMotion: 'reduce', viewport: { width: 1120, height: 720 }, hasTouch: true })

for (const [scene, id, span] of [
  ['sol', 'EARTH', 300],
  ['trappist-1', 'h', 30],
] as const) {
  test(scene + ' shares an exact overview and lets you select a tiny planet', async ({ page }) => {
    test.setTimeout(120_000)
    const expand = page.getByRole('button', { name: 'Expand controls' })
    const tab = (name: string) => page.getByRole('tab', { name, exact: true }).click()
    const button = (name: string) => page.getByRole('button', { name, exact: true })
    await page.goto('/' + scene)
    await expand.click({ timeout: 25000 })
    await tab('SCALE')
    await button('system').click()
    const scale = page.locator('.distanceDetails')
    await expect(scale).toHaveText('Planets 20× · star 5×')
    await button('Play at 1h/s').click()
    await expect(button('Pause at 1h/s')).toBeVisible()
    await expand.click()
    await tab('TIME')
    await expect(page.locator('.playbackRateValue')).toHaveText('1h/s')
    await page.getByTitle('Faster').click()
    await expect(page.locator('.playbackRateValue')).toHaveText(scene === 'sol' ? '1d/s' : '6h/s')
    await page.getByTitle('Pause', { exact: true }).click()
    await tab('SYSTEM')
    await page.getByRole('button', { name: /Create snapshot URL/ }).click()
    const link = await page.locator('.advancedSnapshotUrlValue').innerText()
    const decoded = decodeSnapshotDocument(new URL(link).pathname.split('/').pop()!)
    if (!decoded.ok) throw new Error(decoded.error.message)
    const view = decoded.document as SceneSnapshotV2
    expect(view.scale).toMatchObject({ planetScaleMultiplier: 20, sunScaleMultiplier: 5 })
    expect(view.camera.radius * 2 * Math.tan((Math.PI * 25) / 180)).toBeCloseTo(span, 5)
    await page.goto(link)
    await expect(expand).toBeVisible({ timeout: 25000 })
    await expect(scale).toHaveText('Planets 20× · star 5×')
    const dot = page.locator('.planetMarker[data-body-id="' + id + '"]')
    await expect(dot).toBeVisible()
    const box = await dot.boundingBox()
    if (!box) throw new Error('Expected projected marker')
    // Miss both the mesh and the six-pixel dot. The touch target is wider.
    if (scene === 'sol') await page.mouse.click(box.x + 11, box.y + 3)
    else await page.touchscreen.tap(box.x + 19, box.y + 3)
    await expect(scale).toHaveText('')
    await expand.click()
    await tab('GUIDES')
    await expect(page.getByRole('combobox', { name: 'Focus' })).toHaveValue(id)
  })
}
