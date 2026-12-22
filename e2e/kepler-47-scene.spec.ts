import { expect, test, type Page } from '@playwright/test'

import { decodeSnapshotDocument } from '../src/snapshot/sceneSnapshotCodec.js'
import type { SceneSnapshotV2 } from '../src/snapshot/sceneSnapshotV2.js'

test.use({ viewport: { width: 960, height: 640 } })

const tab = (page: Page, name: string) => page.getByRole('tab', { name, exact: true }).click()
const expand = (page: Page) => page.getByRole('button', { name: 'Expand controls' }).click({ timeout: 25000 })

async function share(page: Page) {
  await tab(page, 'SYSTEM')
  await page.getByRole('button', { name: /Create snapshot URL/ }).click()
  const link = await page.locator('.advancedSnapshotUrlValue').innerText()
  const path = new URL(link).pathname
  expect(path).toMatch(/^\/kepler-47\/s\/[\w-]+$/)
  const decoded = decodeSnapshotDocument(path.split('/').pop()!)
  if (!decoded.ok) throw new Error(decoded.error.message)
  expect(decoded.document).toMatchObject({ v: 2, sceneId: 'kepler-47' })
  return { link, view: decoded.document as SceneSnapshotV2 }
}

test('Kepler-47 loads on b, picks the planet, and restores distinct B and b links', async ({ page }) => {
  test.setTimeout(150000)
  const errors: string[] = []
  page.on('pageerror', (e) => errors.push(e.message))
  await page.goto('/kepler-47')
  await expect(page).toHaveTitle('Orrery | Kepler-47')
  await expect(page.getByRole('button', { name: 'Expand controls' })).toBeVisible({ timeout: 25000 })
  await page.locator('.sceneCanvas').click()
  await expect(page.getByRole('complementary')).toHaveAccessibleName('Kepler-47 b')
  await page.reload()
  await expand(page)
  await tab(page, 'GUIDES')
  const focus = page.getByRole('combobox', { name: 'Focus' })
  await expect(focus).toHaveValue('planet-b')
  await expect(focus.getByRole('option')).toHaveText([
    'Kepler-47 A',
    'Kepler-47 B',
    'Kepler-47 b',
    'Kepler-47 d',
    'Kepler-47 c',
  ])
  const planet = await share(page)
  expect(planet.view.focusBodyId).toBe('planet-b')
  expect(planet.view.scale).toMatchObject({ planetScaleMultiplier: 1, sunScaleMultiplier: 1 })
  await tab(page, 'ORBITS')
  await page.getByText('Orbit Paths', { exact: true }).click()
  await tab(page, 'SCALE')
  await page.getByTitle('Solar scale preset').click()
  await tab(page, 'GUIDES')
  await page.getByText('Labels', { exact: true }).click()
  await expect(focus).toHaveValue('star-a')
  await expect(page.locator('.labelBox:visible')).toHaveCount(5)
  await focus.selectOption('star-b')
  await expect(page.getByRole('button', { name: 'Face the star' })).toBeDisabled()
  await page.keyboard.press('r')
  const companion = await share(page)
  expect(companion.view.focusBodyId).toBe('star-b')
  expect(companion.view.camera.radius).toBeCloseTo(4 * 0.338 * 0.6957 * 5, 5)
  expect(companion.view.scale).toMatchObject({ planetScaleMultiplier: 100, sunScaleMultiplier: 5 })
  for (const { link, view } of [companion, planet]) {
    await page.goto(link)
    await expand(page)
    await tab(page, 'GUIDES')
    await expect(focus).toHaveValue(view.focusBodyId)
    await tab(page, 'ORBITS')
    await expect(page.getByRole('checkbox', { name: 'Orbit Paths' })).toBeChecked({ checked: view.orbitPaths.enabled })
    const saved = await share(page)
    expect(saved.view.camera).toEqual(view.camera)
    expect(saved.view.scale).toEqual(view.scale)
  }
  expect(errors).toEqual([])
})

test('Kepler-47 playback moves both ways and stops advancing at both survey limits', async ({ page }) => {
  test.setTimeout(90000)
  await page.goto('/kepler-47')
  await expand(page)
  await tab(page, 'TIME')
  const slider = page.locator('.playbackSlider')
  const time = async () => parseFloat(await page.locator('.playbackTimeValue').last().innerText())
  const start = await time()
  await page.getByTitle('Forward direction').click()
  await expect.poll(time).toBeGreaterThan(start)
  await page.getByTitle('Reverse direction').click()
  await expect.poll(time).toBeLessThan(start)
  await page.getByTitle('Pause', { exact: true }).click()
  await slider.press('Home')
  await page.getByTitle('Step back 60s').click()
  await expect(page.locator('.playbackTimeMono')).toHaveText('2009-05-14T00:00:00')
  await slider.press('End')
  await page.getByTitle('Step forward 60s').click()
  await expect(page.locator('.playbackTimeMono')).toHaveText('2013-05-11T00:00:00')
  await tab(page, 'SCALE')
  await page.getByTitle('Solar scale preset').click()
  await page.getByTitle('Planetary scale preset').click()
  await tab(page, 'GUIDES')
  await expect(page.getByRole('combobox')).toHaveValue('planet-b')
})

test('Kepler-47 illumination is invariant when switching focus between either star and a planet', async ({ page }) => {
  await page.goto('/kepler-47?e2e=1')
  await page.waitForFunction(() => window.__tspice_viewer__rendered_scene)
  const samples = await page.evaluate(async () => {
    const probe = window.__tspice_viewer__e2e?.sampleBodyLighting
    if (!probe) throw new Error('Missing lighting probe')
    const values = []
    for (const focus of ['planet-b', 'star-a', 'star-b']) values.push(await probe('planet-b', focus))
    return values
  })
  for (const { lit, dark } of samples) {
    expect(lit - dark).toBeGreaterThan(25)
    expect(Math.abs(lit - samples[0].lit)).toBeLessThanOrEqual(3)
    expect(Math.abs(dark - samples[0].dark)).toBeLessThanOrEqual(3)
  }
})

test('the smaller sun is separately pickable above b on a narrow screen', async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 844 })
  await page.goto('/kepler-47')
  await expect(page.getByRole('button', { name: 'Expand controls' })).toBeVisible({ timeout: 25000 })
  // Center of the orange disk at the fixed arrival epoch and viewport.
  await page.mouse.click(304, 119)
  await expect(page.getByRole('complementary')).toHaveAccessibleName('Kepler-47 B')
})

test('the B label clears the disk of A in the narrow binary view at playback end', async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 844 })
  await page.goto('/kepler-47')
  await expand(page)
  await tab(page, 'TIME')
  await page.locator('.playbackSlider').press('End')
  await tab(page, 'SCALE')
  await page.getByTitle('Solar scale preset').click()
  await tab(page, 'GUIDES')
  await page.getByText('Labels', { exact: true }).click()
  await page.getByRole('button', { name: 'Collapse controls' }).click()
  await page.keyboard.press('r')
  await expect(page.locator('.labelBox:visible')).toHaveCount(2)
  const label = page.locator('.labelBox').filter({ hasText: /^Kepler-47 B$/ })
  // Reset centers A at (195, 422), with a projected radius of 33 CSS pixels.
  await expect
    .poll(async () => {
      const box = await label.boundingBox()
      if (!box) return 0
      const dx = Math.max(box.x - 195, 195 - box.x - box.width, 0)
      const dy = Math.max(box.y - 422, 422 - box.y - box.height, 0)
      return Math.hypot(dx, dy)
    })
    .toBeGreaterThan(33)
})

for (const id of ['d', 'c']) {
  test(`${id} promotes both cloud fields on focus and restores its daylight link`, async ({ page }) => {
    test.setTimeout(120000)
    const maps = new Set<string>()
    const errors: string[] = []
    page.on('pageerror', (e) => errors.push(e.message))
    page.on('console', (msg) => {
      if (msg.type() === 'error' && msg.text().includes('Shader')) errors.push(msg.text())
    })
    page.on('response', (res) => {
      const path = new URL(res.url()).pathname
      if (res.ok() && path.includes(`/kepler-47${id}-`)) maps.add(path)
    })
    await page.goto('/kepler-47')
    await expand(page)
    await expect.poll(() => maps.size).toBe(2)
    const preview = ['2048-color.jpg', '2048-optics.png'].map((file) => `/static/mips/kepler-47${id}-` + file + '.png')
    expect(maps).toEqual(new Set(preview))
    await tab(page, 'GUIDES')
    await page.getByRole('combobox', { name: 'Focus' }).selectOption(`planet-${id}`)
    const detail = ['2048-color.jpg', '2048-optics.png'].map(
      (file) => `/static/textures/planets/kepler-47${id}-` + file,
    )
    await expect.poll(() => maps.size).toBe(4)
    expect(maps).toEqual(new Set([...preview, ...detail]))
    const { link, view } = await share(page)
    expect(view.focusBodyId).toBe(`planet-${id}`)
    await page.goto(link)
    await expand(page)
    const restored = (await share(page)).view
    expect(restored.camera).toEqual(view.camera)
    expect(restored.player.etSec).toBe(view.player.etSec)
    expect(errors).toEqual([])
  })
}

async function dragRight(page: Page) {
  await page.mouse.move(775, 300)
  await page.mouse.down()
  await page.mouse.move(835, 300, { steps: 3 })
  await page.mouse.up()
}

test('the rolled arrival pans with a drag and Solar follows viewport rotation', async ({ page }) => {
  test.setTimeout(150000)
  await page.goto('/kepler-47')
  await expand(page)
  const home = (await share(page)).view
  expect(Math.abs(home.camera.lookRoll)).toBeCloseTo(Math.PI, 2)
  await page.keyboard.down('Shift')
  await dragRight(page)
  await page.keyboard.up('Shift')
  const pan = (await share(page)).view
  // At arrival the camera sits near +Z, looking down -Z with -Y at the top.
  expect(pan.camera.target[0]).toBeGreaterThan(0)
  await tab(page, 'SCALE')
  await page.getByTitle('Solar scale preset').click()
  const wide = (await share(page)).view
  expect(wide.orbitPaths.enabled).toBe(true)
  expect(wide.camera.radius).toBeLessThan(350)
  await page.setViewportSize({ width: 390, height: 844 })
  await page.waitForTimeout(300)
  const tall = (await share(page)).view
  expect(tall.camera.lookRoll).toBeCloseTo(Math.PI / 2)
  expect(tall.camera.radius).toBeGreaterThan(wide.camera.radius)
  await page.setViewportSize({ width: 960, height: 640 })
  await page.waitForTimeout(300)
  expect((await share(page)).view.camera).toEqual(wide.camera)
})

test('a drag stops automatic framing and Solar respects an explicit orbit path choice', async ({ page }) => {
  test.setTimeout(150000)
  await page.goto('/kepler-47')
  await expand(page)
  await tab(page, 'SCALE')
  await page.getByTitle('Solar scale preset').click()
  const wide = (await share(page)).view
  await dragRight(page)
  const moved = (await share(page)).view.camera
  expect(moved.yaw).toBeGreaterThan(wide.camera.yaw)
  await page.setViewportSize({ width: 1024, height: 768 })
  await page.waitForTimeout(300)
  expect((await share(page)).view.camera).toEqual(moved)
  await tab(page, 'ORBITS')
  await page.getByText('Orbit Paths', { exact: true }).click()
  await tab(page, 'SCALE')
  await page.getByTitle('Solar scale preset').click()
  expect((await share(page)).view.orbitPaths.enabled).toBe(false)
})

test('inspecting b and recentering keep center drags north and east', async ({ page }) => {
  test.setTimeout(150000)
  await page.goto('/kepler-47')
  const canvas = page.locator('.sceneCanvas')
  await expect(page.getByRole('button', { name: 'Expand controls' })).toBeVisible({ timeout: 25000 })
  const capture = async () => {
    await expand(page)
    const { camera } = (await share(page)).view
    await page.getByRole('button', { name: 'Collapse controls' }).click()
    return camera
  }
  const drag = async (dx: number, dy: number) => {
    const { x, y, width, height } = (await canvas.boundingBox())!
    await page.mouse.move(x + width / 2, y + height / 2)
    await page.mouse.down()
    await page.mouse.move(x + width / 2 + dx, y + height / 2 + dy, { steps: 5 })
    await page.mouse.up()
  }
  const home = await capture()
  await canvas.click()
  await expect(page.getByRole('complementary')).toHaveAccessibleName('Kepler-47 b')
  await drag(0, -80)
  const up = await capture()
  // The controller uses +Y, while the planet's north pole is near -Y.
  expect(up.pitch).toBeLessThan(home.pitch - 0.2)
  expect(up.yaw).toBeCloseTo(home.yaw, 2)
  expect(up.lookRoll).toBe(home.lookRoll)
  expect(up.lookYaw).toBe(home.lookYaw)
  await page.keyboard.press('Escape')
  await drag(-80, 0)
  const left = await capture()
  expect(left.lookYaw).toBe(0)
  expect(left.yaw).toBeLessThan(up.yaw - 0.2)
  expect(left.pitch).toBeCloseTo(up.pitch, 2)
})
