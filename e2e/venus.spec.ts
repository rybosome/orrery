import { expect, test } from '@playwright/test'

import { decodeSnapshotDocument } from '../src/snapshot/sceneSnapshotCodec.js'
import type { SceneSnapshotV2 } from '../src/snapshot/sceneSnapshotV2.js'

test('Venus takes its tilted daylight pose on focus and reset, leaving a saved orbit alone', async ({ page }) => {
  test.setTimeout(120_000)
  // Keep the focused disk above the 205 px detail threshold while limiting
  // the number of fragments drawn on software WebGL during the round trip.
  await page.setViewportSize({ width: 800, height: 500 })
  const requests = new Set<string>()
  page.on('request', (request) => requests.add(new URL(request.url()).pathname))
  const expand = page.getByRole('button', { name: 'Expand controls' })
  const collapse = page.getByRole('button', { name: 'Collapse controls' })
  const tab = (name: string) => page.getByRole('tab', { name, exact: true }).click()
  const focus = page.getByRole('combobox', { name: 'Focus' })
  const share = async () => {
    await tab('SYSTEM')
    await page.getByRole('button', { name: /Create snapshot URL/ }).click()
    const link = await page.locator('.advancedSnapshotUrlValue').innerText()
    const decoded = decodeSnapshotDocument(new URL(link).pathname.split('/').pop()!)
    if (!decoded.ok) throw new Error(decoded.error.message)
    await collapse.click()
    return { link, doc: decoded.document as SceneSnapshotV2 }
  }

  await page.goto('/sol')
  await expand.click({ timeout: 30_000 })
  await tab('GUIDES')
  await expect(focus).toHaveValue('EARTH')
  await focus.selectOption('VENUS')
  await expect.poll(() => requests.has('/static/textures/planets/venus/weather-small.png')).toBe(true)
  const { doc } = await share()
  expect(doc.focusBodyId).toBe('VENUS')
  expect(doc.player.etSec).toBe(0)
  // Geometric Sun and IAU_VENUS pole at J2000, independently evaluated with CSPICE.
  expect(doc.camera.yaw).toBeCloseTo(-0.633218633, 6)
  expect(doc.camera.pitch).toBeCloseTo(-0.00227406, 6)
  expect(doc.camera.lookRoll).toBeCloseTo(-0.050537489, 6)
  expect(doc.camera.radius).toBeCloseTo(0.01832669155, 8)

  await page.mouse.move(320, 210)
  await page.mouse.down()
  await page.mouse.move(450, 275, { steps: 4 })
  await page.mouse.up()
  await expand.click()
  const moved = await share()
  expect(moved.doc.camera.yaw).not.toBeCloseTo(doc.camera.yaw, 3)
  await page.goto(moved.link)
  await expand.click({ timeout: 30_000 })
  const restored = await share()
  expect(restored.doc.camera).toEqual(moved.doc.camera)

  await page.keyboard.press('r')
  await expand.click()
  const reset = await share()
  expect(reset.doc.camera).toEqual(doc.camera)
  expect(requests.has('/static/textures/planets/venus.png')).toBe(false)
})
