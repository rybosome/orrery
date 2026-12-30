import { expect, test, type Page } from '@playwright/test'

import { decodeSnapshotDocument } from '../src/snapshot/sceneSnapshotCodec.js'
import type { SceneSnapshotV2 } from '../src/snapshot/sceneSnapshotV2.js'
import pack from '../custom-kernels/trappist-1/pack.json' with { type: 'json' }

async function shareView(page: Page) {
  await page.getByRole('button', { name: /Create snapshot URL/ }).click()
  const link = await page.locator('.advancedSnapshotUrlValue').innerText()
  const decoded = decodeSnapshotDocument(new URL(link).pathname.split('/').pop()!)
  if (!decoded.ok) throw new Error(decoded.error.message)
  return { link, camera: (decoded.document as SceneSnapshotV2).camera }
}

for (const [planet, radius] of [
  ['c', 0.02001],
  ['d', 0.01438],
  ['e', 0.01679],
  ['f', 0.01907],
  ['g', 0.02061],
  ['h', 0.01378],
] as const) {
  test(`TRAPPIST-1 opens on b, restores a shared view of ${planet} and can return to b`, async ({ page }) => {
    // The two navigations, preset switches and several live frames of e run on SwiftShader.
    // Each cold start still has its own 25s deadline.
    test.setTimeout(process.env.CI && planet === 'e' ? 240_000 : 120_000)
    await page.setViewportSize({ width: 900, height: 650 })
    const loaded = new Set<string>()
    page.on('response', (response) => {
      if (response.ok() || response.status() === 304) loaded.add(new URL(response.url()).pathname)
    })
    const expectSurfaces = async (initialFocus: 'b' | 'c' | 'd' | 'e' | 'f' | 'g' | 'h') => {
      const paths: string[] = []
      for (const id of ['b', 'c', 'd', 'f', 'g', 'h']) {
        const detail = ['b', 'c', 'd'].includes(id) ? '4k' : '2k'
        const roughness = id === 'h' ? 'roughness-2k.jpg' : `roughness-${detail}.png`
        for (const channel of ['albedo-4k.jpg', `normal-${detail}.jpg`, roughness]) {
          const file = `trappist-1${id}-${channel}`
          if (initialFocus === id) paths.push(`/static/mips/${file}.png`)
          paths.push(`/static/textures/planets/${file}`)
        }
      }
      // The ocean needs eight fields for a coherent first frame.
      if (planet === 'e') {
        for (const file of [
          'albedo.jpg',
          'normal.jpg',
          'water.png',
          'roughness.png',
          'low.png',
          'high.png',
          'low-normal.jpg',
          'high-normal.jpg',
        ]) {
          paths.push('/static/mips/trappist-1e-' + file + '.png', '/static/textures/planets/trappist-1e-' + file)
        }
      }
      await expect.poll(() => paths.filter((path) => !loaded.has(path))).toEqual([])
    }
    await page.goto('/trappist-1')
    await expect(page).toHaveTitle('Orrery | TRAPPIST-1')
    const expand = page.getByRole('button', { name: 'Expand controls' })
    await expect(expand).toBeVisible({ timeout: 25_000 })
    await expand.click()
    await page.getByRole('tab', { name: 'GUIDES', exact: true }).click()
    const focus = page.getByRole('combobox')
    await expect(focus).toHaveValue('b')
    await expect(focus.getByRole('option')).toHaveText([
      'TRAPPIST-1',
      ...'bcdefgh'.split('').map((k) => 'TRAPPIST-1 ' + k),
    ])
    for (const path of pack.kernels) expect(loaded.has('/static/kernels/' + path)).toBe(true)
    await page.getByRole('tab', { name: 'ORBITS', exact: true }).click()
    await expect(page.getByRole('checkbox', { name: 'Orbit Paths' })).not.toBeChecked()
    await page.getByRole('tab', { name: 'SCALE', exact: true }).click()
    await expect(page.getByTitle('Planetary scale preset')).toHaveAttribute('aria-pressed', 'true')
    await page.getByTitle('Solar scale preset').click()
    await expect(page.getByTitle('Solar scale preset')).toHaveAttribute('aria-pressed', 'true')
    await page.getByTitle('Planetary scale preset').click()
    await page.getByRole('tab', { name: 'GUIDES', exact: true }).click()
    await expect(focus).toHaveValue('b')
    expect([...loaded].some((url) => url.startsWith('/static/textures/planets/trappist-1e-'))).toBe(false)
    await focus.selectOption(planet)
    await expectSurfaces('b')
    await page.getByRole('tab', { name: 'TIME', exact: true }).click()
    await page.getByTitle('Step forward 60s').click()
    const time = await page.locator('.playbackTimeValue').last().innerText()
    await page.getByRole('tab', { name: 'SYSTEM', exact: true }).click()
    const { link, camera } = await shareView(page)
    expect(camera.orbitUp).toBe('y')
    expect(camera.radius).toBeCloseTo(radius, 5)
    expect(new URL(link).pathname).toMatch(/^\/trappist-1\/s\/[A-Za-z0-9_-]+$/)

    loaded.clear()
    await page.goto(link)
    await expect(expand).toBeVisible({ timeout: 25_000 })
    await expand.click()
    await page.getByRole('tab', { name: 'GUIDES', exact: true }).click()
    await expect(focus).toHaveValue(planet)
    await page.getByRole('tab', { name: 'TIME', exact: true }).click()
    await expect(page.locator('.playbackTimeValue').last()).toHaveText(time)
    await expect(page.getByText('Invalid shared snapshot URL', { exact: false })).toHaveCount(0)
    await page.getByRole('tab', { name: 'SYSTEM', exact: true }).click()
    expect((await shareView(page)).camera).toEqual(camera)
    await page.getByRole('tab', { name: 'GUIDES', exact: true }).click()
    await expectSurfaces(planet)
    if (planet === 'e') expect([...loaded].some((url) => url.includes('trappist-1e-strait-'))).toBe(false)
    await focus.selectOption('b')
    await page.getByRole('tab', { name: 'SYSTEM', exact: true }).click()
    expect((await shareView(page)).camera.radius).toBeCloseTo(0.03257, 5)
  })
}

for (const id of ['e', 'f', 'g', 'h']) {
  test(`TRAPPIST-1 ${id} keeps its illuminated hemisphere when focus moves to the host`, async ({ page }) => {
    await page.goto('/trappist-1?e2e=1')
    await page.waitForFunction(() => window.__tspice_viewer__rendered_scene)
    const [planet, star] = await page.evaluate(async (bodyId) => {
      const probe = window.__tspice_viewer__e2e?.sampleBodyLighting
      if (!probe) throw new Error('Missing lighting probe')
      return [await probe(bodyId, bodyId), await probe(bodyId, 'star')]
    }, id)
    // The probe reads linear 8-bit color. Dark rock on h spans about 15 levels here.
    expect(planet.lit - planet.dark).toBeGreaterThan(id === 'h' ? 10 : 25)
    expect(Math.abs(planet.lit - star.lit)).toBeLessThanOrEqual(3)
    expect(Math.abs(planet.dark - star.dark)).toBeLessThanOrEqual(3)
  })
}

test('dragging orbits b on independent axes and Reset restores the star view', async ({ page }) => {
  await page.setViewportSize({ width: 1000, height: 650 })
  await page.goto('/trappist-1')
  await page.getByRole('button', { name: 'Expand controls' }).click({ timeout: 25000 })
  await page.getByRole('tab', { name: 'SYSTEM', exact: true }).click()
  const capture = async () => (await shareView(page)).camera
  const drag = async (dx: number, dy: number) => {
    await page.mouse.move(800, 300)
    await page.mouse.down()
    await page.mouse.move(800 + dx, 300 + dy, { steps: 3 })
    await page.mouse.up()
  }
  const home = await capture()
  expect(home.orbitUp).toBe('y')
  expect(home.pitch).toBeCloseTo(0)
  expect(home.lookRoll).toBeCloseTo(0)
  expect(home.radius).toBeCloseTo(0.03257, 5)
  await drag(80, 0)
  const horizontal = await capture()
  expect(horizontal.yaw).toBeLessThan(home.yaw)
  expect(horizontal.pitch).toBeCloseTo(home.pitch)
  await drag(0, 80)
  const vertical = await capture()
  expect(vertical.yaw).toBeCloseTo(horizontal.yaw)
  expect(vertical.pitch).toBeLessThan(horizontal.pitch)
  await page.keyboard.press('r')
  expect(await capture()).toEqual(home)
})
