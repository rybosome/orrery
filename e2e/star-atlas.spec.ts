import { expect, test, type Page, type Locator } from '@playwright/test'

const button = (page: Page, name: string) => page.getByRole('button', { name, exact: true })

async function openAtlas(page: Page) {
  const launch = button(page, 'Star atlas')
  await expect(launch).toBeVisible({ timeout: 60000 })
  await launch.click()
  const map = page.locator('.atlasMap canvas')
  await expect(map).toHaveAttribute('data-region', 'Solar neighborhood')
  return map
}

// The opening field is 55 ly across, centered on the pair.
async function positions(canvas: Locator) {
  const { x, y, width, height } = (await canvas.boundingBox())!
  const scale = Math.min(width, height) / 55
  const dx = 10.442 * scale,
    dy = 3.86 * scale
  return {
    sun: { x: x + width / 2 + dx, y: y + height / 2 + dy },
    trappist: { x: x + width / 2 - dx, y: y + height / 2 - dy },
  }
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

// The distance badge only illuminates the midpoint while hovering over the destination.
async function midpointInk(canvas: Locator) {
  return canvas.evaluate((el) => {
    const map = el as HTMLCanvasElement
    const { data } = map.getContext('2d')!.getImageData(map.width / 2 - 42, map.height / 2 - 8, 84, 16)
    let bright = 0
    for (let i = 1; i < data.length; i += 4) if (data[i] > 180) bright++
    return bright
  })
}

test('the sky and atlas offer the same trip, with the destination reversed on arrival', async ({ page }) => {
  test.setTimeout(165_000)
  await page.setViewportSize({ width: 1024, height: 710 })
  const layers: string[] = []
  page.on('request', (r) => {
    if (r.url().includes('/static/atlas/')) layers.push(r.url())
  })
  await page.goto('/sol')
  await expect(button(page, 'Star atlas')).toBeVisible({ timeout: 60000 })
  await page.mouse.move(790, 340)
  await page.mouse.down()
  await page.mouse.move(423, 337, { steps: 6 })
  await page.mouse.up()
  await button(page, 'Explore TRAPPIST-1 in the sky').click({ timeout: 10000 })
  const card = page.locator('.chartCallout section')
  const skyText = await card.innerText()
  const outbound = page.getByRole('link', { name: 'Travel to TRAPPIST-1 b' })
  await expect(outbound).toHaveAttribute('href', '/trappist-1')
  await button(page, 'Close details').click()
  expect(layers).toHaveLength(0)

  const map = await openAtlas(page)
  await expect.poll(() => layers.length).toBe(3)
  const { sun, trappist } = await positions(map)
  expect(await isOrange(map, sun)).toBe(false)
  expect(await isOrange(map, trappist)).toBe(true)
  await page.mouse.move(sun.x, sun.y)
  await expect.poll(() => midpointInk(map)).toBeLessThan(40)
  await page.mouse.move(trappist.x, trappist.y)
  await expect.poll(() => midpointInk(map)).toBeGreaterThan(40)
  await page.mouse.click(trappist.x, trappist.y)
  await page.mouse.move(450, 480)
  await expect.poll(() => midpointInk(map)).toBeLessThan(40)
  await expect(card).toBeVisible()
  expect(await card.innerText()).toBe(skyText)
  await expect(page.locator('.chartCallout polyline')).toHaveAttribute('points', /^[\d.]+,[\d.]+ /)
  await page.setViewportSize({ width: 844, height: 390 })
  const landscape = await positions(map)
  await expect
    .poll(async () => {
      const panel = (await card.boundingBox())!
      return landscape.trappist.y - (panel.y + panel.height)
    })
    .toBeGreaterThan(15)
  await outbound.click()
  await expect(page).toHaveURL(/\/trappist-1$/)
  await page.setViewportSize({ width: 390, height: 844 })
  const there = await openAtlas(page)
  const reverse = await positions(there)
  expect(await isOrange(there, reverse.sun)).toBe(true)
  expect(await isOrange(there, reverse.trappist)).toBe(false)
  await page.mouse.click(reverse.sun.x, reverse.sun.y)
  const back = page.getByRole('link', { name: 'Travel to Earth' })
  await expect(back).toHaveAttribute('href', '/sol')
  const rect = (await card.boundingBox())!
  expect(rect.y).toBeGreaterThan(reverse.sun.y)
  expect(rect.y + rect.height).toBeLessThan((await there.boundingBox())!.y + (await there.boundingBox())!.height - 34)
  await back.click()
  await expect(page).toHaveURL(/\/sol$/)
})

test('one camera spans the neighborhood and disk, with separate pane and expanded guides', async ({ page }) => {
  test.setTimeout(100_000)
  await page.emulateMedia({ reducedMotion: 'reduce' })
  await page.goto('/sol')
  const map = await openAtlas(page)
  await expect(button(page, 'Range rings')).toHaveAttribute('aria-pressed', 'true')
  await button(page, 'Hide guides').click()
  await button(page, 'Expand atlas').click()
  await expect(button(page, 'Grid lines')).toHaveAttribute('aria-pressed', 'true')
  await map.hover()
  for (let i = 0; i < 17; i++) await page.mouse.wheel(i % 2 ? 200 : -135, 120)
  await expect(map).toHaveAttribute('data-region', 'Milky Way')
  await page.keyboard.press('Escape')
  await expect(button(page, 'Hide guides')).toHaveAttribute('aria-pressed', 'true')
  await expect(map).toHaveAttribute('data-region', 'Milky Way')
  await button(page, 'Fit both systems').click()
  await expect(map).toHaveAttribute('data-region', 'Solar neighborhood')
  const { sun } = await positions(map)
  await page.mouse.click(sun.x, sun.y)
  await expect(page.getByText('Current system')).toBeVisible()
  await expect(page.locator('.chartCallout a')).toHaveCount(0)
  await page.keyboard.press('Escape')
  await page.keyboard.press('Escape')
  await expect(map).toHaveCount(0)
  await expect(button(page, 'Star atlas')).toBeFocused()
})
