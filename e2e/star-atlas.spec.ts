import { deflateRawSync, inflateRawSync } from 'node:zlib'
import { expect, test, type Page, type Locator } from '@playwright/test'

const button = (page: Page, name: string) => page.getByRole('button', { name, exact: true })

async function openAtlas(page: Page, region = 'Solar neighborhood') {
  const launch = button(page, 'Expand controls')
  await expect(launch).toBeVisible({ timeout: 60000 })
  await launch.click()
  const tabs = page.getByRole('tab')
  await expect(tabs.first()).toHaveText('ATLAS')
  await expect(tabs.first()).toHaveAttribute('aria-selected', 'true')
  await expect(tabs.nth(1)).toHaveText('TIME')
  const map = page.getByRole('tabpanel', { name: 'ATLAS' }).locator('canvas')
  await expect(map).toHaveAttribute('data-region', region)
  return map
}

// The opening field is 55 ly across, centered on the current system.
async function positions(canvas: Locator, fromTrappist = false) {
  const { x, y, width, height } = (await canvas.boundingBox())!
  const scale = Math.min(width, height) / 55
  const dx = 20.885 * scale,
    dy = 7.719 * scale
  const center = { x: x + width / 2, y: y + height / 2 }
  const sun = fromTrappist ? { x: center.x + dx, y: center.y + dy } : center
  const trappist = fromTrappist ? center : { x: center.x - dx, y: center.y - dy }
  return { sun, trappist }
}

async function selectKepler(page: Page) {
  const map = await openAtlas(page)
  // Ten zoom steps bring both regions into view, centered near their midpoint.
  for (let i = 0; i < 10; i++) await page.keyboard.press('-')
  await expect(map).toHaveAttribute('data-region', 'Orion Arm')
  const { x, y, width, height } = (await map.boundingBox())!
  const scale = Math.min(width, height) / (55 * 1.58 ** 10)
  const kepler = { x: x + width / 2 - 1612.25 * scale, y: y + height / 2 - 284.08 * scale }
  // The region name can change several frames before the marker reaches this zoom level.
  await expect.poll(() => isOrange(map, kepler)).toBe(true)
  await page.mouse.click(kepler.x, kepler.y)
}

async function isOrange(canvas: Locator, p: { x: number; y: number }) {
  return canvas.evaluate((el, point) => {
    const map = el as HTMLCanvasElement
    const rect = map.getBoundingClientRect()
    const x = ((point.x - rect.x) * map.width) / rect.width,
      y = ((point.y - rect.y) * map.height) / rect.height
    const [r, g, b] = map.getContext('2d')!.getImageData(x, y, 1, 1).data
    return r > g && g > b
  }, p)
}

// Sample the distance badge half way from Sol to TRAPPIST-1.
async function midpointInk(canvas: Locator) {
  return canvas.evaluate((el) => {
    const map = el as HTMLCanvasElement
    const scale = Math.min(map.width, map.height) / 55
    const { data } = map
      .getContext('2d')!
      .getImageData(map.width / 2 - 10.442 * scale - 42, map.height / 2 - 3.86 * scale - 8, 84, 16)
    let bright = 0
    for (let i = 1; i < data.length; i += 4) if (data[i] > 180) bright++
    return bright
  })
}

test('the sky and atlas offer the same trip, with the destination reversed on arrival', async ({ page }) => {
  // Both round trips keep the full-resolution map for pixel checks and
  // render three scenes on software WebGL. Only extend the overall CI budget.
  test.setTimeout(process.env.CI ? 300_000 : 165_000)
  await page.setViewportSize({ width: 1024, height: 710 })
  const layers: string[] = []
  page.on('request', (r) => {
    if (r.url().includes('/static/atlas/')) layers.push(r.url())
  })
  await page.goto('/sol')
  await expect(button(page, 'Expand controls')).toBeVisible({ timeout: 60000 })
  await page.mouse.move(790, 340)
  await page.mouse.down()
  await page.mouse.move(423, 337, { steps: 6 })
  await page.mouse.up()
  const marker = button(page, 'Explore TRAPPIST-1 in the sky')
  const label = marker.getByText('TRAPPIST-1')
  await expect(marker).toBeVisible()
  await expect(label).toBeHidden()
  await marker.hover()
  await expect(label).toBeVisible()
  await marker.click()
  await expect(label).toBeHidden()
  const card = page.locator('.chartCallout section')
  const skyCard = await card.innerHTML()
  const survey = button(page, 'System survey')
  await survey.click()
  const dialog = page.getByRole('dialog', { name: /TRAPPIST-1/ })
  await expect(dialog).toBeVisible()
  await expect(button(page, 'Sky')).toBeVisible()
  await dialog.getByRole('tab', { name: 'Observed' }).click()
  await page.keyboard.press('Escape')
  await expect(dialog).toBeHidden()
  await expect(survey).toBeFocused()
  await expect(marker).toHaveAttribute('aria-expanded', 'true')
  const outbound = page.getByRole('link', { name: 'Travel to TRAPPIST-1 b' })
  await expect(outbound).toHaveAttribute('href', '/trappist-1')
  await button(page, 'Close details').click()
  await expect(marker).not.toBeFocused()
  await expect(marker).toHaveCSS('box-shadow', 'none')
  await expect(label).toBeHidden()
  await marker.press('Enter')
  await expect(card).toBeVisible()
  await page.keyboard.press('Escape')
  await expect(marker).toBeFocused()
  await page.locator('.sceneCanvas').click()
  await expect(marker).not.toBeFocused()
  await expect(label).toBeHidden()
  await expect(marker).toHaveCSS('box-shadow', 'none')
  expect(layers).toHaveLength(0)

  const map = await openAtlas(page)
  await expect(survey).toHaveCount(0)
  await expect.poll(() => layers.length).toBe(3)
  await expect(page.getByRole('group', { name: 'Systems', exact: true })).toHaveCount(0)
  const { sun, trappist } = await positions(map)
  expect(await isOrange(map, sun)).toBe(false)
  expect(await isOrange(map, trappist)).toBe(true)
  await page.mouse.move(sun.x, sun.y)
  await expect.poll(() => midpointInk(map)).toBeLessThan(40)
  await page.mouse.move(trappist.x, trappist.y)
  await expect.poll(() => midpointInk(map)).toBeGreaterThan(40)
  await page.mouse.click(trappist.x, trappist.y)
  await page.mouse.move(500, 480)
  await expect.poll(() => midpointInk(map)).toBeGreaterThan(40)
  await button(page, 'Close details').click()
  await expect.poll(() => midpointInk(map)).toBeLessThan(40)
  await page.mouse.click(trappist.x, trappist.y)
  await expect(card).toBeVisible()
  expect(await card.innerHTML()).toBe(skyCard)
  await card.getByRole('button', { name: 'System survey' }).click()
  await expect(dialog).toBeVisible()
  await expect(button(page, 'Atlas')).toBeVisible()
  const overview = dialog.getByRole('tabpanel', { name: 'Overview' })
  await expect(overview).toContainText('447')
  await expect(overview.getByRole('heading')).toHaveText([
    'Observations',
    'Reconstruction',
    'Interpretation',
    'How close was the model?',
  ])
  await expect(overview).toContainText('337 of 447 transits')
  await expect(overview.getByRole('listitem').first()).toContainText('130 of 161')
  await button(page, '30 sec').click()
  await expect(overview).toContainText('252 of 447 transits')
  await expect(overview.getByRole('listitem').first()).toContainText('99 of 161')
  await button(page, '5 min').click()
  await expect(overview).toContainText('437 of 447 transits')
  await expect(dialog.getByRole('tab')).toHaveText(['Overview', 'Observed', 'Modeled', 'Imagined', 'Field guide'])
  await dialog.getByRole('tab', { name: 'Imagined' }).click()
  await dialog.getByRole('button', { name: 'Read about TRAPPIST-1 e' }).click()
  await expect(dialog.getByRole('article')).toContainText('The Breakwater')
  await expect(page).toHaveURL(/\/sol$/)
  await page.keyboard.press('Escape')
  await expect(dialog).toBeHidden()
  await expect(survey).toBeFocused()
  await expect(page.locator('.chartCallout polyline')).toHaveAttribute('points', /^[\d.]+,[\d.]+ /)
  await page.setViewportSize({ width: 844, height: 390 })
  const landscape = await positions(map)
  await expect
    .poll(async () => {
      const panel = (await card.boundingBox())!
      return landscape.trappist.y - (panel.y + panel.height)
    })
    .toBeGreaterThan(15)
  await expect(survey).toBeInViewport({ ratio: 1 })
  await expect(outbound).toBeInViewport({ ratio: 1 })
  await outbound.click()
  await expect(page).toHaveURL(/\/trappist-1$/)
  await page.setViewportSize({ width: 390, height: 844 })
  const there = await openAtlas(page)
  const reverse = await positions(there, true)
  expect(await isOrange(there, reverse.sun)).toBe(true)
  expect(await isOrange(there, reverse.trappist)).toBe(false)
  await page.mouse.click(reverse.sun.x, reverse.sun.y)
  await expect(card).toContainText('Sol (our system)')
  await expect(survey).toHaveCount(0)
  const back = page.getByRole('link', { name: 'Travel to Earth' })
  await expect(back).toHaveAttribute('href', '/sol')
  const rect = (await card.boundingBox())!
  expect(rect.y).toBeGreaterThan(reverse.sun.y)
  expect(rect.y + rect.height).toBeLessThan((await there.boundingBox())!.y + (await there.boundingBox())!.height - 34)
  await back.click()
  await expect(page).toHaveURL(/\/sol$/)
})

test('Kepler-47 gives both close sky directions independent cards matching the atlas', async ({ page }) => {
  test.setTimeout(process.env.CI ? 300_000 : 240_000)
  await page.emulateMedia({ reducedMotion: 'reduce' })
  await page.setViewportSize({ width: 1024, height: 710 })
  const toKepler = page.getByRole('link', { name: 'Travel to Kepler-47 b' })
  const toTrappist = page.getByRole('link', { name: 'Travel to TRAPPIST-1 b' })
  await page.goto('/sol')
  await selectKepler(page)
  await expect(page.locator('.chartCallout section')).toContainText('3,343 light-years away')
  const survey = button(page, 'System survey')
  await survey.click()
  const dialog = page.getByRole('dialog', { name: /Kepler-47/i })
  await expect(dialog).toBeVisible()
  const overview = dialog.getByRole('tabpanel', { name: 'Overview' })
  await expect(overview).toContainText('nine-minute gap')
  await expect(overview.getByRole('listitem').first()).toContainText('10 of 24')
  await expect(overview).toContainText('18 of 34 transits')
  await button(page, '30 min').press('Enter')
  await expect(overview).toContainText('29 of 34 transits')
  await expect(page).toHaveURL(/\/sol$/)
  await button(page, 'Close system survey').click()
  await expect(dialog).toBeHidden()
  await toKepler.click()
  await expect(page).toHaveURL(/\/kepler-47$/)
  const region = await openAtlas(page, 'Orion Arm')
  // Selecting the neighborhood resolves the close pair on the map.
  const { x, y, width, height } = (await region.boundingBox())!
  const scale = Math.min(width, height) / 5000
  await page.mouse.click(x + width / 2 - 1612.25 * scale, y + height / 2 - 284.08 * scale)
  await expect(page.getByText('Current system')).toBeVisible()
  await expect(survey).toBeVisible()
  await expect(toKepler).toHaveCount(0)
  await page.keyboard.press('Escape')
  await page.mouse.click(x + width / 2 + 1612.25 * scale, y + height / 2 + 284.08 * scale)
  await expect(region).toHaveAttribute('data-region', 'Solar neighborhood')
  const { trappist } = await positions(region)
  await page.mouse.click(trappist.x, trappist.y)
  await expect(page.locator('.chartCallout section')).toContainText('3,329 light-years away')
  const atlasCard = await page.locator('.chartCallout section').innerHTML()
  await survey.click()
  await expect(page.getByRole('dialog', { name: /TRAPPIST-1/ })).toContainText('447')
  await expect(page).toHaveURL(/\/kepler-47$/)
  await button(page, 'Close system survey').click()
  await expect(toTrappist).toHaveAttribute('href', '/trappist-1')
  // The travel action sits above both markers in the neighborhood view.
  await page.setViewportSize({ width: 844, height: 390 })
  await expect
    .poll(async () => {
      const pair = await positions(region)
      const card = (await page.locator('.chartCallout section').boundingBox())!
      return pair.trappist.y - (card.y + card.height)
    })
    .toBeGreaterThan(15)
  await button(page, 'Close details').click()
  await page.setViewportSize({ width: 1024, height: 710 })

  // Look toward local +Z, keeping b clear of the nearby pair.
  await page.getByRole('tab', { name: 'SYSTEM', exact: true }).click()
  await page.getByRole('button', { name: /Create snapshot URL/ }).click()
  const path = await page.locator('.advancedSnapshotUrlValue').innerText()
  const snapshot = JSON.parse(inflateRawSync(Buffer.from(path.split('/').at(-1)!, 'base64url')).toString())
  Object.assign(snapshot.camera, {
    radius: 0.29,
    yaw: Math.PI / 2,
    pitch: -0.26,
    lookYaw: 0,
    lookPitch: 0,
    lookRoll: 0,
  })
  await page.goto('/kepler-47/s/' + deflateRawSync(JSON.stringify(snapshot)).toString('base64url'))
  const sol = button(page, 'Explore Sol in the sky')
  const nearby = button(page, 'Explore TRAPPIST-1 in the sky')
  await expect(sol).toBeVisible({ timeout: 60000 })
  await expect(nearby).toBeVisible()
  await expect(sol.getByText('Sol')).toBeVisible()
  await expect(nearby.getByText('TRAPPIST-1')).toBeVisible()
  const distance = async () => Math.abs((await sol.boundingBox())!.x - (await nearby.boundingBox())!.x)
  await expect.poll(distance).toBeGreaterThanOrEqual(44)
  await sol.press('Enter')
  await expect(survey).toHaveCount(0)
  const earth = page.getByRole('link', { name: 'Travel to Earth' })
  await expect(earth).toHaveAttribute('href', '/sol')
  await expect(toTrappist).toHaveCount(0)
  await nearby.click()
  await expect(earth).toHaveCount(0)
  expect(await page.locator('.chartCallout section').innerHTML()).toBe(atlasCard)
  await expect(toTrappist).toHaveAttribute('href', '/trappist-1')
  await survey.press('Space')
  await expect(page.getByRole('dialog', { name: /TRAPPIST-1/ })).toContainText('447')
  await button(page, 'Sky').click()
  await expect(page).toHaveURL(/\/kepler-47\/s\//)
  await expect(survey).toBeFocused()
  await page.keyboard.press('Escape')
  await expect(nearby).toBeFocused()
  await page.setViewportSize({ width: 390, height: 844 })
  await expect.poll(distance).toBeGreaterThanOrEqual(44)
  await sol.getByText('Sol').click()
  await expect(earth).toBeInViewport({ ratio: 1 })
  await nearby.getByText('TRAPPIST-1').click()
  await expect(survey).toBeInViewport({ ratio: 1 })
  await expect(toTrappist).toBeInViewport({ ratio: 1 })
  const card = (await page.locator('.chartCallout section').boundingBox())!
  const controls = (await page.locator('.sceneOverlayCollapsed').boundingBox())!
  expect(card.y + card.height).toBeLessThan(controls.y)
  await toTrappist.click()
  await expect(page).toHaveURL(/\/trappist-1$/)
  await page.setViewportSize({ width: 390, height: 844 })
  await selectKepler(page)
  await expect(toKepler).toHaveAttribute('href', '/kepler-47')
})

test('atlas preserves the guide and camera across sizes and recenters when reopened', async ({ page }) => {
  // CI redraws the software-rendered scene behind both atlas sizes on each wheel event.
  test.setTimeout(process.env.CI ? 210_000 : 150_000)
  await page.emulateMedia({ reducedMotion: 'reduce' })
  await page.goto('/sol')
  const map = await openAtlas(page)
  const guides = page.getByRole('combobox', { name: 'Chart guides' })
  const caption = page.locator('.atlasGuide span')
  await expect(guides).toHaveValue('rings')
  await expect(caption).toBeHidden()
  await guides.selectOption('grid')
  await expect(caption).toBeVisible()
  await expect(caption).toHaveText('Grid')
  await button(page, 'Expand atlas').click()
  await expect(guides).toHaveValue('grid')
  await page.keyboard.press('g')
  await expect(guides).toHaveValue('off')
  await expect(caption).toHaveText('Off')
  await expect(caption).toBeHidden()
  await map.hover()
  for (let i = 0; i < 17; i++) await page.mouse.wheel(i % 2 ? 200 : -135, 120)
  await expect(map).toHaveAttribute('data-region', 'Milky Way')
  await page.keyboard.press('Escape')
  await expect(guides).toHaveValue('off')
  await expect(map).toHaveAttribute('data-region', 'Milky Way')
  const zoom = button(page, 'Zoom controls')
  await expect(zoom).toHaveAttribute('aria-expanded', 'false')
  await zoom.hover()
  await button(page, 'Center on current system').click()
  await expect(map).toHaveAttribute('data-region', 'Solar neighborhood')
  await map.hover()
  await expect(zoom).toHaveAttribute('aria-expanded', 'false')
  await zoom.press('Enter')
  await page.keyboard.press('Tab')
  await expect(button(page, 'Zoom in')).toBeFocused()
  await page.keyboard.press('Escape')
  await expect(zoom).toBeFocused()
  await expect(button(page, 'Zoom in')).toBeHidden()
  const { sun } = await positions(map)
  await page.mouse.click(sun.x, sun.y)
  await expect(page.getByText('Current system')).toBeVisible()
  await expect(page.locator('.chartCallout a')).toHaveCount(0)
  await expect(button(page, 'System survey')).toHaveCount(0)
  await page.keyboard.press('Escape')
  await page.keyboard.press('ArrowRight')
  await page.getByRole('tab', { name: 'TIME' }).click()
  await expect(map).toHaveCount(0)
  await page.getByRole('tab', { name: 'ATLAS' }).click()
  await expect(map).toBeVisible()
  await expect(guides).toHaveValue('off')
  await page.mouse.click(sun.x, sun.y)
  await expect(page.getByText('Current system')).toBeVisible()
  await page.keyboard.press('Escape')
  await page.keyboard.press('Escape')
  await expect(map).toHaveCount(0)
  await expect(button(page, 'Expand controls')).toBeFocused()
})

test.describe('touch atlas', () => {
  test.use({ hasTouch: true, viewport: { width: 390, height: 844 }, reducedMotion: 'reduce' })

  test('the magnifier allows repeated taps and closes on the next map interaction', async ({ page }) => {
    test.setTimeout(100_000)
    await page.goto('/trappist-1')
    const map = await openAtlas(page)
    const zoom = button(page, 'Zoom controls')
    const { sun, trappist } = await positions(map, true)
    await page.touchscreen.tap(trappist.x, trappist.y)
    await expect(page.getByText('Current system')).toBeVisible()
    await button(page, 'System survey').tap()
    await expect(page.getByRole('dialog', { name: /TRAPPIST-1/ })).toBeVisible()
    await button(page, '2 min').tap()
    await expect(page.getByRole('tabpanel', { name: 'Overview' })).toContainText('400 of 447 transits')
    await expect(button(page, 'Close system survey')).toBeInViewport({ ratio: 1 })
    await expect(page.getByRole('tab', { name: 'Overview' })).toBeInViewport({ ratio: 1 })
    await button(page, 'Close system survey').tap()
    await button(page, 'Close details').tap()
    await zoom.tap()
    await button(page, 'Zoom in').tap()
    await expect.poll(() => isOrange(map, sun)).toBe(false)
    await button(page, 'Zoom out').tap()
    await expect.poll(() => isOrange(map, sun)).toBe(true)
    await zoom.tap()
    await expect(button(page, 'Zoom out')).toBeHidden()
    await zoom.tap()
    await page.touchscreen.tap(sun.x, sun.y)
    await expect(zoom).toHaveAttribute('aria-expanded', 'false')
    await expect(page.getByRole('link', { name: 'Travel to Earth' })).toBeVisible()
  })
})
