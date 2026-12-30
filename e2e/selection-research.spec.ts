import { expect, test, type Page } from '@playwright/test'

async function selectTrappistB(page: Page) {
  await page.setViewportSize({ width: 1100, height: 700 })
  await page.goto('/trappist-1')
  const controls = page.getByRole('button', { name: 'Expand controls' })
  await expect(controls).toBeVisible({ timeout: 25_000 })
  await page.locator('.sceneCanvas').click()
  const panel = page.getByRole('complementary')
  await expect(panel).toHaveAccessibleName('TRAPPIST-1 b')
  const read = panel.getByRole('button', { name: 'Research & art' })
  return { controls, panel, read }
}

test('selection separates the model, sources and artwork', async ({ page }) => {
  const { panel, read } = await selectTrappistB(page)
  await expect(panel).toContainText('Imagined surface')
  await expect(panel).toContainText('Distance from center of mass')
  await panel.getByRole('button', { name: 'Show advanced info' }).click()
  await expect(panel).toContainText('Orbital period')

  await read.press('Space')
  await expect(read).toHaveAttribute('aria-expanded', 'true')
  await expect(panel.getByRole('heading')).toHaveText([
    'Observations',
    'Model & assumptions',
    'Speculative interpretation',
  ])
  await expect(panel).toContainText('Drowned Ring')
  await expect(panel).not.toContainText('Position (X)')
  await expect(panel.getByRole('link', { name: /Webb eclipse graph/ })).toHaveAttribute(
    'href',
    /^https:\/\/science\.nasa\.gov\//,
  )
  await expect(panel.getByRole('link', { name: /Gillon/ })).toHaveAttribute(
    'href',
    'https://doi.org/10.1038/s41550-026-02806-9',
  )
  await expect(panel.getByRole('link', { name: /Agol/ })).toHaveAttribute('href', 'https://doi.org/10.3847/PSJ/abd022')
  await expect(panel.getByRole('link', { name: /Our research notes/ })).toHaveAttribute(
    'href',
    /custom-kernels\/trappist-1\/README.md$/,
  )

  await read.click()
  await expect(panel).toContainText('Position (X)')
})

test('research follows the inspected body when focus changes', async ({ page }) => {
  // Six successive targets, including the two cloud layers on e, render in software on CI.
  // This is the total interaction budget. The 25s startup and individual assertions stay bounded.
  test.setTimeout(process.env.CI ? 180_000 : 90_000)
  const { controls, panel, read } = await selectTrappistB(page)
  await controls.click()
  await page.getByRole('tab', { name: 'GUIDES', exact: true }).click()
  const focus = page.getByRole('combobox', { name: 'Focus' })
  const inspect = page.getByRole('button', { name: 'Inspect', exact: true })
  await focus.selectOption('e')
  await expect(panel).toContainText('Distance to TRAPPIST-1 e')
  await read.click()
  await expect(panel).toContainText('Drowned Ring')
  await inspect.press('Space')
  await expect(panel).toHaveAccessibleName('TRAPPIST-1 e')
  await expect(panel).toContainText('Imagined surface')
  await expect(panel).toContainText('The Breakwater')
  await expect(panel.getByRole('link', { name: /Glidden/ })).toHaveAttribute('href', /adf62e$/)
  await expect(panel).not.toContainText('Drowned Ring')
  await expect(panel.getByRole('link', { name: /Transit times/ })).toHaveAttribute('href', /#L322-L370$/)
  await focus.selectOption('c')
  await inspect.click()
  await expect(panel).toHaveAccessibleName('TRAPPIST-1 c')
  await expect(panel).toContainText('Imagined surface')
  await expect(panel).toContainText('The Crossing')
  await focus.selectOption('d')
  await inspect.click()
  await expect(panel).toHaveAccessibleName('TRAPPIST-1 d')
  await expect(panel).toContainText('Imagined surface')
  await expect(panel).toContainText('The Cleft')
  await expect(panel.getByRole('link', { name: /Piaulet-Ghorayeb/ })).toHaveAttribute(
    'href',
    'https://doi.org/10.3847/1538-4357/adf207',
  )
  await focus.selectOption('f')
  await inspect.click()
  await expect(panel).toHaveAccessibleName('TRAPPIST-1 f')
  await expect(panel).toContainText('Imagined surface')
  await expect(panel).toContainText('The Offset')
  await expect(panel.getByRole('link', { name: /Transit times/ })).toHaveAttribute('href', /#L371-L403$/)
  await expect(panel.getByRole('link', { name: /Lim et al/ })).toHaveAttribute(
    'href',
    'https://doi.org/10.3847/1538-3881/ae990a',
  )
  await focus.selectOption('g')
  await inspect.click()
  await expect(panel).toHaveAccessibleName('TRAPPIST-1 g')
  await expect(panel).toContainText('30 crossings')
  await expect(panel).toContainText('Imagined surface')
  await expect(panel).toContainText('The Comb')
  await expect(panel.getByRole('link', { name: /Transit times/ })).toHaveAttribute('href', /#L404-L433$/)
  await focus.selectOption('h')
  await inspect.click()
  await expect(panel).toHaveAccessibleName('TRAPPIST-1 h')
  await expect(panel).toContainText('14 crossings')
  await expect(panel).toContainText('Imagined surface')
  await expect(panel).toContainText('The Missing Rim')
  await expect(panel.getByRole('link', { name: /Transit times/ })).toHaveAttribute('href', /#L434-L447$/)
  await expect(panel.getByRole('link', { name: /Peacock et al/ })).toHaveAttribute(
    'href',
    'https://doi.org/10.3847/1538-3881/aeb943',
  )
  await focus.selectOption('star')
  await inspect.click()
  await expect(panel).toHaveAccessibleName('TRAPPIST-1')
  await expect(panel).toContainText('447 measurements')
  await inspect.click()
  await expect(panel).toHaveCount(0)
})

test('research stays scrollable above the controls on a small screen', async ({ page }) => {
  await page.setViewportSize({ width: 360, height: 600 })
  await page.goto('/trappist-1')
  const controls = page.getByRole('button', { name: 'Expand controls' })
  await expect(controls).toBeVisible({ timeout: 25_000 })
  await page.locator('.sceneCanvas').click()
  const panel = page.getByRole('complementary')
  const toggle = panel.getByRole('button', { name: 'Research & art' })
  await toggle.click()
  const last = panel.getByText(/Drowned Ring/)
  await last.scrollIntoViewIfNeeded()
  await expect(last).toBeInViewport({ ratio: 1 })
  await expect(toggle).toBeInViewport({ ratio: 1 })
  await expect(controls).toBeInViewport({ ratio: 1 })
  await toggle.click()
  await expect(panel).toContainText('Orbital velocity')
})

test('Solar System selections keep the Sun reference and original controls', async ({ page }) => {
  await page.goto('/sol')
  await expect(page.getByRole('button', { name: 'Expand controls' })).toBeVisible({ timeout: 25_000 })
  await page.locator('.sceneCanvas').click()
  const panel = page.getByRole('complementary', { name: 'Earth' })
  await expect(panel).toContainText('Distance from Sun')
  await expect(panel.getByRole('button', { name: 'Research & art' })).toHaveCount(0)
  await panel.getByRole('button', { name: 'Show advanced info' }).click()
  await expect(panel).toContainText('Position (X)')
})
