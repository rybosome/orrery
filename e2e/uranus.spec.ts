import { expect, test } from '@playwright/test'
import { PNG } from 'pngjs'

import { createDefaultSceneSnapshotV1 } from '../src/snapshot/sceneSnapshot.js'
import { encodeSnapshotDocument } from '../src/snapshot/sceneSnapshotCodec.js'
import type { SceneSnapshotV2 } from '../src/snapshot/sceneSnapshotV2.js'

test('Sol streams Uranus weather and restores the pale north cap above a bluer disk', async ({ page }) => {
  test.setTimeout(90_000)
  // November 10, 2022, at 40° phase. Resize the paused view without changing the camera.
  const { player, scale, guides, orbitPaths, system, rendering } = createDefaultSceneSnapshotV1()
  const north: SceneSnapshotV2 = {
    v: 2,
    sceneId: 'sol',
    focusBodyId: 'URANUS',
    camera: {
      target: [0, 0, 0],
      radius: 0.07641014,
      yaw: -2.34030653,
      pitch: 0.41028962,
      lookYaw: 0,
      lookPitch: 0,
      lookRoll: -1.61423926,
    },
    player: { ...player, etSec: 721350669.2 },
    scale,
    guides,
    orbitPaths,
    system: { ...system, animatedSky: false },
    rendering,
  }

  const files = new Set<string>()
  const errors: string[] = []
  page.on('pageerror', (error) => errors.push(error.message))
  page.on('response', (response) => {
    const file = new URL(response.url()).pathname.split('/static/textures/planets/')[1]
    if (!file?.startsWith('uranus')) return
    if (response.ok() || response.status() === 304) files.add(file)
    else errors.push(file)
  })
  // Keep adaptive streaming enabled and allow the full tier even on memory-constrained runners.
  await page.addInitScript(() => Object.defineProperty(navigator, 'deviceMemory', { value: 8 }))
  await page.setViewportSize({ width: 800, height: 480 })
  await page.goto('/sol/s/' + encodeSnapshotDocument(north))
  const medium = ['uranus-2022/medium.png', 'uranus-2022/preview.png']
  await expect.poll(() => [...files].sort(), { timeout: 25_000 }).toEqual(medium)
  await page.setViewportSize({ width: 1024, height: 800 })
  await expect.poll(() => [...files].sort(), { timeout: 25_000 }).toEqual(['uranus-2022/full.png', ...medium])

  // Compare two sunlit strips on either side of the cap boundary, allowing for GPU rounding.
  const { width, height, data } = PNG.sync.read(await page.locator('.sceneCanvas').screenshot())
  function blueExcess(offset: number) {
    let sum = 0
    for (let x = width / 2; x < width / 2 + 128; x++) {
      const i = 4 * ((height / 2 + offset) * width + x)
      sum += data[i + 2] - data[i]
    }
    return sum / 128
  }
  const cap = blueExcess(-120)
  const lowerDisk = blueExcess(120)
  expect(cap).toBeGreaterThan(12)
  expect(lowerDisk).toBeGreaterThan(cap + 8)

  await page.getByRole('button', { name: 'Expand controls' }).click()
  await page.getByRole('tab', { name: 'GUIDES' }).click()
  await expect(page.getByRole('combobox', { name: 'Focus' })).toHaveValue('URANUS')
  await page.getByRole('button', { name: 'Inspect', exact: true }).click()
  const panel = page.getByRole('complementary', { name: 'Uranus' })
  await expect(panel).toContainText('Distance from Sun')
  await expect(panel).not.toContainText('November 2022')
  await page.getByRole('button', { name: 'Orrery help' }).click()
  const help = page.getByRole('dialog', { name: 'Orrery Help' })
  await help.getByText('Sources & credits', { exact: true }).click()
  await help.getByText('Uranus · November 2022 weather').click()
  await expect(help.getByText(/The Epsilon ring widens/)).toBeVisible()
  await expect(help.getByRole('link', { name: /French et al/ })).toHaveAttribute(
    'href',
    'https://arxiv.org/abs/2401.04634',
  )
  await expect(help.getByRole('link', { name: /Hubble OPAL/ })).toHaveAttribute(
    'href',
    'https://doi.org/10.17909/T9G593',
  )
  await help.getByRole('button', { name: 'Close help' }).click()
  expect(errors).toEqual([])
})

test('Epsilon changes from reflection to silhouette across the Milky Way at ordinary Sol focus', async ({ page }) => {
  test.setTimeout(90_000)
  const { player, scale, guides, orbitPaths, system, rendering } = createDefaultSceneSnapshotV1()
  const arrival: SceneSnapshotV2 = {
    v: 2,
    sceneId: 'sol',
    focusBodyId: 'URANUS',
    camera: {
      target: [0, 0, 0],
      radius: 0.10500492823415501,
      yaw: 2.5895984329866697,
      pitch: 0.9762996915940848,
      lookYaw: 0,
      lookPitch: 0,
      lookRoll: -1.8137505427999092,
    },
    player: { ...player, etSec: 0 },
    scale,
    guides,
    orbitPaths,
    system: { ...system, animatedSky: true, skyTwinkle: false },
    rendering,
  }
  const rings: string[] = []
  page.on('request', (req) => {
    if (req.url().includes('uranus-ring')) rings.push(req.url())
  })
  await page.setViewportSize({ width: 1440, height: 960 })
  await page.goto('/sol/s/' + encodeSnapshotDocument(arrival))
  await expect(page.getByRole('button', { name: 'Expand controls' })).toBeVisible({ timeout: 30_000 })
  // Measure local contrast, allowing the sky to run. These are full viewport
  // coordinates in the first-focus benchmark, including the viewer border.
  await expect
    .poll(
      async () => {
        const { width, data } = PNG.sync.read(await page.screenshot())
        function contrast(x: number, y: number) {
          const green = (row: number) => data[4 * (row * width + x) + 1]
          return green(y) - (green(y - 4) + green(y + 4)) / 2
        }
        return [contrast(220, 417) > 6, contrast(1040, 98) < -4, contrast(267, 494) > 6]
      },
      { timeout: 25_000 },
    )
    .toEqual([true, true, true])
  expect(rings).toEqual([])
})
