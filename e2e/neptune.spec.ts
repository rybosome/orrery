import { expect, test } from '@playwright/test'
import { decodeSnapshotDocument } from '../src/snapshot/sceneSnapshotCodec.js'
import type { SceneSnapshotV2 } from '../src/snapshot/sceneSnapshotV2.js'

test('Sol streams the Neptune pair on focus and restores the same weather and camera', async ({ page }) => {
  test.setTimeout(120_000)
  // At this size the framed globe fits the medium tier, even on low-memory devices.
  await page.setViewportSize({ width: 900, height: 620 })
  const files = new Set<string>()
  const errors: string[] = []
  page.on('pageerror', (e) => errors.push(e.message))
  page.on('console', (message) => {
    if (message.type() === 'error' && message.text().includes('Shader Error')) errors.push(message.text())
  })
  page.on('response', (response) => {
    const path = new URL(response.url()).pathname
    if (path.endsWith('/neptune.png')) errors.push(path)
    const file = path.split('/neptune-1989/')[1]
    if (file && (response.ok() || response.status() === 304)) files.add(file)
  })
  const group = (level: string) => ['color.png', 'optics.png'].map((name) => level + '/' + name)
  const ready = () =>
    expect.poll(() => Array.from(files).sort(), { timeout: 25_000 }).toEqual([...group('medium'), ...group('preview')])
  const controls = page.getByRole('button', { name: 'Expand controls' })
  const tab = (name: string) => page.getByRole('tab', { name, exact: true }).click()
  const focus = page.getByRole('combobox', { name: 'Focus' })
  const snapshot = async () => {
    await tab('SYSTEM')
    await page.getByRole('button', { name: /Create snapshot URL/ }).click()
    const link = await page.locator('.advancedSnapshotUrlValue').innerText()
    const decoded = decodeSnapshotDocument(new URL(link).pathname.split('/').pop()!)
    if (!decoded.ok) throw new Error(decoded.error.message)
    return { link, doc: decoded.document as SceneSnapshotV2 }
  }
  await page.goto('/sol')
  await controls.click({ timeout: 25_000 })
  await tab('GUIDES')
  await expect(focus).toHaveValue('EARTH')
  await expect.poll(() => Array.from(files).sort()).toEqual(group('preview'))
  await focus.selectOption('NEPTUNE')
  await ready()
  await page.getByRole('button', { name: 'Inspect', exact: true }).click()
  const panel = page.getByRole('complementary', { name: 'Neptune' })
  await expect(panel).toContainText('Distance from Sun')
  await expect(panel).not.toContainText('14 August 1989')
  await page.getByRole('button', { name: 'Orrery help' }).click()
  const help = page.getByRole('dialog', { name: 'Orrery Help' })
  await help.getByText('Sources & credits', { exact: true }).click()
  await help.getByText('Neptune · 14 August 1989 weather').click()
  await expect(help.getByRole('link', { name: /Voyager 2 ISS/ })).toHaveAttribute(
    'href',
    'https://pds-rings.seti.org/voyager/iss/calib_images.html',
  )
  await help.getByRole('button', { name: 'Close help' }).click()
  await tab('TIME')
  await page.getByTitle('Step forward 60s').click()
  const { link, doc } = await snapshot()
  expect(doc.player.etSec).toBe(60)
  expect(doc.focusBodyId).toBe('NEPTUNE')
  files.clear()
  await page.goto(link)
  await controls.click({ timeout: 25_000 })
  await tab('GUIDES')
  await expect(focus).toHaveValue('NEPTUNE')
  await ready()
  const restored = await snapshot()
  expect(restored.doc.camera).toEqual(doc.camera)
  expect(restored.doc.player.etSec).toBe(doc.player.etSec)
  expect(errors).toEqual([])
})
