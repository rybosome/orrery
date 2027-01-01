import { expect, test, type Page } from '@playwright/test'

// These checks use CSS layout and accessible names. Keep the desktop viewport
// but give the software renderer fewer pixels to redraw behind the survey.
test.use({ viewport: { width: 1100, height: 700 }, deviceScaleFactor: 0.5 })

async function selectArrival(page: Page, system: 'TRAPPIST-1' | 'Kepler-47' = 'TRAPPIST-1') {
  await page.goto('/' + system.toLowerCase())
  const controls = page.getByRole('button', { name: 'Expand controls' })
  await expect(controls).toBeVisible({ timeout: 25_000 })
  await page.locator('.sceneCanvas').click()
  const panel = page.getByRole('complementary')
  await expect(panel).toHaveAccessibleName(system + ' b')
  const expand = panel.getByRole('button', { name: 'Show advanced info' })
  const read = panel.getByRole('button', { name: /Field guide/ })
  const dialog = page.getByRole('dialog', { name: system })
  const guide = dialog.getByRole('tab', { name: 'Field guide', exact: true })
  const entry = dialog.locator('.researchPanel').first()
  const close = dialog.getByRole('button', { name: 'Close system survey' })
  return { controls, panel, expand, read, dialog, guide, entry, close }
}

test('the expanded inspector opens the field guide at the selected world and restores live data', async ({ page }) => {
  const { panel, expand, read, guide, entry } = await selectArrival(page)
  await expect(panel).toContainText('Imagined surface')
  await expect(panel).toContainText('Distance from center of mass')
  await expect(panel.getByRole('button')).toHaveCount(1)
  await expand.click()
  await expect(panel).toContainText('Orbital period')

  await read.press('Space')
  await expect(guide).toHaveAttribute('aria-selected', 'true')
  await expect(entry.getByRole('heading')).toHaveText(['Observed', 'Model & assumptions', 'Imagined'])
  await expect(entry).toContainText('Drowned Ring')
  await expect(entry.getByRole('link', { name: /Webb eclipse graph/ })).toHaveAttribute(
    'href',
    /^https:\/\/science\.nasa\.gov\//,
  )
  await expect(entry.getByRole('link', { name: /Gillon/ })).toHaveAttribute(
    'href',
    'https://doi.org/10.1038/s41550-026-02806-9',
  )
  await expect(entry.getByRole('link', { name: /Dayside temperature/ })).toHaveAttribute(
    'href',
    /trappist-1-b-dayside-temperature-comparison\/$/,
  )
  await expect(entry.getByRole('link', { name: /Our research notes/ })).toHaveAttribute(
    'href',
    /custom-kernels\/trappist-1\/README.md$/,
  )

  await page.keyboard.press('Escape')
  await expect(read).toBeFocused()
  await expect(panel).toContainText('Position (X)')
  await panel.getByRole('button', { name: 'Show basic info' }).click()
  await expect(read).toHaveCount(0)
})

test('field guide follows inspection and comparing other planets leaves focus and selection alone', async ({
  page,
}) => {
  test.setTimeout(process.env.CI ? 240_000 : 90_000)
  const { controls, panel, expand, read, dialog, guide, entry, close } = await selectArrival(page)
  await controls.click()
  await page.getByRole('tab', { name: 'GUIDES', exact: true }).click()
  const focus = page.getByRole('combobox', { name: 'Focus' })
  const inspect = page.getByRole('button', { name: 'Inspect', exact: true })
  await focus.selectOption('e')
  await expect(panel).toContainText('Distance to TRAPPIST-1 e')
  await expand.click()
  await read.click()
  await expect(entry).toContainText('Drowned Ring')
  await close.click()

  await inspect.press('Space')
  await expect(panel).toHaveAccessibleName('TRAPPIST-1 e')
  await read.click()
  await expect(entry).toContainText('The Breakwater')
  await expect(entry.getByRole('link', { name: /Behind the artwork/ })).toHaveAttribute(
    'href',
    /planet-art\/trappist-1e\/README.md$/,
  )
  await expect(entry.getByRole('link', { name: /Glidden/ })).toHaveAttribute('href', /adf62e$/)
  await expect(entry.getByRole('link', { name: /Transit times/ })).toHaveAttribute('href', /#L322-L370$/)

  await dialog.getByRole('tab', { name: 'Observed' }).click()
  await expect(dialog.locator('.transitMark')).toHaveCount(447)
  await expect(dialog.locator('.detailMark')).toHaveCount(11)
  await expect(dialog.getByRole('tabpanel')).toContainText('nine minutes apart')
  const model = dialog.getByRole('tab', { name: 'Modeled' })
  await model.click()
  await expect(model).toHaveAttribute('aria-selected', 'true')
  await expect(dialog.getByRole('row', { name: /^f / })).toContainText('60.5 min')
  await expect(dialog.locator('details')).toHaveCount(0)
  await model.press('Home')
  const overview = dialog.getByRole('tabpanel', { name: 'Overview' })
  await expect(overview).toContainText('half an hour later')
  await expect(overview.getByRole('link', { name: /Agol/ })).toHaveAttribute(
    'href',
    'https://doi.org/10.3847/PSJ/abd022',
  )
  await expect(overview.getByRole('link', { name: /Timing checks/ })).toHaveAttribute(
    'href',
    /trappist-1\/validation\/README.md$/,
  )
  await expect(overview.getByRole('link', { name: /Rotation and climate/ })).toHaveAttribute('href', /201731620$/)
  await expect(overview.getByRole('listitem')).toHaveCount(7)
  await dialog.getByRole('tab', { name: 'Overview' }).press('End')
  await expect(entry).toContainText('The Breakwater')

  await dialog.getByRole('tab', { name: 'Imagined' }).click()
  await dialog.getByRole('button', { name: 'Read about TRAPPIST-1 c', exact: true }).click()
  await expect(guide).toHaveAttribute('aria-selected', 'true')
  await expect(entry).toContainText('The Crossing')
  await expect(entry).toContainText('Venus')
  await expect(entry).toContainText('thin, cloudless layer of carbon dioxide')
  await expect(entry.getByRole('link', { name: /Zieba/ })).toHaveAttribute(
    'href',
    'https://doi.org/10.1038/s41586-023-06232-z',
  )
  await close.click()
  await expect(focus).toHaveValue('e')
  await expect(panel).toHaveAccessibleName('TRAPPIST-1 e')

  await focus.selectOption('star')
  await inspect.click()
  await expect(panel).toHaveAccessibleName('TRAPPIST-1')
  await read.click()
  await expect(entry).toContainText('205 km')
  await expect(entry.getByRole('link', { name: /Opening positions/ })).toHaveAttribute(
    'href',
    /epoch-checkpoints\.csv#L18$/,
  )
  await close.click()
  await inspect.click()
  await expect(panel).toHaveCount(0)
})

test('TRAPPIST-1 portraits open the corresponding field guide entries and sources', async ({ page }) => {
  test.setTimeout(process.env.CI ? 150_000 : 60_000)
  const { panel, expand, read, dialog, guide, entry, close } = await selectArrival(page)
  await expand.click()
  await read.click()
  async function readWorld(id: string, feature: string) {
    await dialog.getByRole('tab', { name: 'Imagined' }).click()
    await dialog.getByRole('button', { name: 'Read about TRAPPIST-1 ' + id, exact: true }).click()
    await expect(guide).toHaveAttribute('aria-selected', 'true')
    await expect(entry).toContainText(feature)
  }

  await readWorld('d', 'The Cleft')
  await expect(entry.getByRole('link', { name: /Piaulet-Ghorayeb/ })).toHaveAttribute(
    'href',
    'https://doi.org/10.3847/1538-4357/adf207',
  )
  await readWorld('f', 'The Offset')
  await expect(entry.getByRole('link', { name: /Transit times/ })).toHaveAttribute('href', /#L371-L403$/)
  await expect(entry.getByRole('link', { name: /Lim et al/ })).toHaveAttribute(
    'href',
    'https://doi.org/10.3847/1538-3881/ae990a',
  )
  await readWorld('g', 'The Comb')
  await expect(dialog.getByRole('article').locator('header')).toContainText('30 transits')
  await expect(entry).toContainText('iron core')
  await expect(entry.getByRole('link', { name: /Transit times/ })).toHaveAttribute('href', /#L404-L433$/)
  await readWorld('h', 'The Missing Rim')
  await expect(dialog.getByRole('article').locator('header')).toContainText('14 transits')
  await expect(entry).toContainText('150 days apart')
  await expect(entry.getByRole('link', { name: /Transit times/ })).toHaveAttribute('href', /#L434-L447$/)
  await expect(entry.getByRole('link', { name: /Peacock et al/ })).toHaveAttribute(
    'href',
    'https://doi.org/10.3847/1538-3881/aeb943',
  )
  await close.click()
  await expect(panel).toHaveAccessibleName('TRAPPIST-1 b')
})

test('the Kepler-47 guide compares the three planets in orbital order', async ({ page }) => {
  test.setTimeout(process.env.CI ? 120_000 : 60_000)
  const { panel, expand, read, dialog, guide, entry, close } = await selectArrival(page, 'Kepler-47')
  await expect(panel).toContainText('Imagined')
  await expand.click()
  await read.click()
  await expect(guide).toHaveAttribute('aria-selected', 'true')
  await expect(dialog.getByRole('article').locator('header')).toContainText('24 transits')
  await expect(entry).toContainText('16-hour spin')
  await expect(entry.getByRole('link', { name: /Transit times/ })).toHaveAttribute('href', /transits\.csv#L2-L32$/)
  await dialog.getByRole('tab', { name: 'Observed' }).click()
  await expect(dialog.locator('.transitMark')).toHaveCount(34)
  await expect(dialog.getByRole('tabpanel')).toContainText('10.8 ± 2.7 h')
  await dialog.getByRole('tab', { name: 'Modeled' }).click()
  await expect(dialog.getByRole('row', { name: /^b / })).toContainText('3.2–10.4 h')
  await dialog.getByRole('tab', { name: 'Imagined' }).click()
  const worlds = dialog.getByRole('button', { name: /^Read about Kepler-47 / })
  await expect(worlds).toHaveCount(3)
  for (const [index, id] of ['b', 'd', 'c'].entries()) {
    await expect(worlds.nth(index)).toHaveAccessibleName('Read about Kepler-47 ' + id)
  }
  const widths = () => worlds.locator('img').evaluateAll((images) => images.map((image) => image.clientWidth))
  const relative = await widths()
  expect(relative[0]).toBeLessThan(relative[1])
  await dialog.getByRole('button', { name: 'Equal size' }).click()
  expect(new Set(await widths()).size).toBe(1)
  await dialog.getByRole('button', { name: 'Relative size' }).click()
  expect(await widths()).toEqual(relative)
  await worlds.nth(1).click()
  await expect(guide).toHaveAttribute('aria-selected', 'true')
  await expect(entry.getByRole('link', { name: /Transit times/ })).toHaveAttribute('href', /transits\.csv#L33-L40$/)
  await expect(entry).toContainText('edge of the brighter star')
  await dialog.getByRole('button', { name: /Kepler-47 c · The Broken Collar/ }).click()
  await expect(entry).toContainText('100 times Earth’s volume')
  await close.click()
  await expect(panel).toHaveAccessibleName('Kepler-47 b')
})

test('the field guide scrolls independently and keeps its close button reachable on a small screen', async ({
  page,
}) => {
  await page.setViewportSize({ width: 360, height: 600 })
  const { controls, panel, expand, read, entry, close } = await selectArrival(page)
  await expand.click()
  await expect(read).toBeInViewport({ ratio: 1 })
  await read.click()
  const last = entry.getByText(/Drowned Ring/)
  await last.scrollIntoViewIfNeeded()
  await expect(last).toBeInViewport({ ratio: 1 })
  await expect(close).toBeInViewport({ ratio: 1 })
  await close.click()
  await expect(controls).toBeInViewport({ ratio: 1 })
  await expect(panel).toContainText('Orbital velocity')
})

test('Solar System selections keep the Sun reference and a data-only inspector', async ({ page }) => {
  await page.goto('/sol')
  await expect(page.getByRole('button', { name: 'Expand controls' })).toBeVisible({ timeout: 25_000 })
  await page.locator('.sceneCanvas').click()
  const panel = page.getByRole('complementary', { name: 'Earth' })
  await expect(panel).toContainText('Distance from Sun')
  await panel.getByRole('button', { name: 'Show advanced info' }).click()
  await expect(panel).toContainText('Position (X)')
  await expect(panel.getByRole('button', { name: /Research & art|Field guide|System survey/ })).toHaveCount(0)
})
