// File-only audit for The Cleft. Pass a built directory, the Orrery repository
// with Playwright installed, and an optional directory for layout screenshots.
// node src/gallery-check.mjs /absolute/build /absolute/orrery [screenshots]
import { strict as assert } from 'node:assert'
import { mkdir, readFile, realpath, stat } from 'node:fs/promises'
import { createRequire } from 'node:module'
import { resolve, sep } from 'node:path'
import { pathToFileURL } from 'node:url'

const [base, repo, captures] = process.argv.slice(2)
if (!base || !repo) throw new Error('Expected BUILD REPO [SCREENSHOT_DIR]')
const root = await realpath(base)
const html = resolve(root, 'review.html')
const source = await readFile(html, 'utf8')
const marker = 'tabs:collections,assets}='
const { images, assets, tabs, names } = JSON.parse(source.split(marker)[1].split('\n')[0])
const urls = [
  ...Object.values(images).map((im) => im.src),
  ...assets.flatMap(([, entries]) => entries.map(([url]) => url)),
]
await Promise.all(
  urls.map(async (url) => {
    const path = await realpath(resolve(root, decodeURIComponent(url)))
    assert(path.startsWith(root + sep) && (await stat(path)).isFile(), url)
  }),
)
for (const rows of Object.values(tabs)) {
  for (const row of rows) {
    for (const key of [row.left, row.right, ...(row.others || [])].filter(Boolean)) assert(images[key], key)
  }
}
console.log(Object.keys(images).length, 'local images,', urls.length, 'local paths checked')
const { chromium } = createRequire(resolve(repo, 'package.json'))('@playwright/test')
const browser = await chromium.launch()
try {
  const page = await browser.newPage({ offline: true })
  page.setDefaultTimeout(10000)
  const failures = []
  page.on('pageerror', (e) => failures.push(e.message))
  page.on('requestfailed', (r) => failures.push(r.url() + ': ' + r.failure().errorText))
  page.on('request', (r) => {
    if (!['data:', 'file:'].includes(new URL(r.url()).protocol)) failures.push('External request ' + r.url())
  })
  const url = pathToFileURL(html).href
  const ready = () =>
    page.evaluate(async () => {
      await document.fonts.ready
      await Promise.all([...document.images].map((img) => img.decode()))
    })
  const screenshot = async (name) => {
    if (!captures) return
    await ready()
    await mkdir(captures, { recursive: true })
    await page.screenshot({ path: resolve(captures, name + '.png'), fullPage: true })
  }
  const frames = page.locator('.pane img')
  const first = Object.values(tabs)[0][0]
  for (const [width, height] of [
    [1440, 880],
    [980, 645],
    [768, 960],
    [390, 844],
    [320, 568],
  ]) {
    await page.setViewportSize({ width, height })
    await page.goto(url)
    await ready()
    assert.equal(await page.evaluate(() => document.documentElement.scrollWidth), width, 'Page overflow')
    assert(await frames.count(), 'Missing frame')
    await screenshot('screen-' + width)
  }
  await page.setViewportSize({ width: 1440, height: 880 })
  await page.goto(url)
  await ready()
  const key = (k) => page.keyboard.press(k)
  if (first.right && !first.others?.length) {
    const divider = page.locator('#divider')
    if (await page.locator('#split').isEnabled()) {
      await key('w')
      await divider.focus()
      await key('ArrowRight')
      assert.equal(await divider.getAttribute('aria-valuenow'), '51')
      await page.locator('#stage').focus()
      await screenshot('wipe')
      await key('b')
      assert(await page.locator('#left').isHidden())
      await key('a')
      assert(await page.locator('#right').isHidden())
      await key('p')
      assert((await page.locator('#left').isVisible()) && (await page.locator('#right').isVisible()))
    }
    if (await page.locator('#locations').isVisible()) {
      await page.locator('[data-place=wedge]').click()
      await screenshot('wedge')
      await page.locator('[data-place=wedge]').click()
    }
    await key('z')
    assert.equal(await page.locator('#native').getAttribute('aria-pressed'), 'true')
    await key('Shift+ArrowRight')
    await key('z')
    await key('g')
    assert.equal(await page.locator('#gray').getAttribute('aria-pressed'), 'true')
    await key('g')
    await key('f')
    assert(await page.locator('aside').isHidden())
    await key('Escape')
    assert(await page.locator('aside').isVisible())
    const right = page.locator('select[aria-label="Second source"]')
    await right.selectOption('')
    assert.equal(await frames.count(), 1)
    await right.selectOption(first.right)
    assert.equal(await page.locator('#right').getAttribute('src'), images[first.right].src)
    await page.locator('#stage').focus()
    await ready()
  }
  await key('d')
  assert(await page.locator('#project').isVisible())
  await screenshot('files')
  await key('Escape')
  await page.locator('#help').click()
  assert(await page.locator('#guide').isVisible())
  await key('Escape')
  if (tabs.orrery) {
    await page.locator('nav [data-group=orrery]').click()
    const select = page.locator('#variant')
    if (await select.isVisible()) {
      const profiles = [...new Set(tabs.orrery.map((row) => images[row.left].source))]
      assert.equal(await select.locator('option').count(), profiles.length)
      for (const sourceId of profiles) {
        await select.selectOption(sourceId)
        assert((await page.locator('#left').getAttribute('src')).startsWith(sourceId + '/'))
        assert.equal(await select.locator('option:checked').textContent(), names[sourceId])
        await ready()
      }
      console.log('Preview profiles', profiles.map((id) => names[id]).join(', '))
    }
  }
  let count = 0
  for (const [group, entries] of Object.entries(tabs)) {
    const seenTags = new Set()
    for (const [n, entry] of entries.entries()) {
      const hash = '#' + group + '/' + (n + 1)
      const expected = [entry.left, entry.right, ...(entry.others || [])].filter(Boolean)
      await page.evaluate((hash) => {
        location.hash = hash
      }, hash)
      await page.waitForFunction((id) => document.querySelector('#stage').dataset.frame === id, hash.slice(1))
      await page.waitForFunction(
        (heading) => document.querySelector('h1').textContent === heading,
        entry.title || images[entry.left].title,
      )
      await ready()
      const actual = await frames.evaluateAll((nodes) =>
        nodes.map((img) => [img.getAttribute('src'), img.naturalWidth, img.naturalHeight]),
      )
      assert.deepEqual(
        actual,
        expected.map((id) => [images[id].src, images[id].w, images[id].h]),
        hash,
      )
      assert(await page.locator('#notice').isHidden(), hash)
      if (!n || (entry.tag && !seenTags.has(entry.tag))) {
        await screenshot(group + '-' + (entry.tag || '1'))
        seenTags.add(entry.tag)
      }
      count++
    }
  }
  assert.deepEqual(failures, [])
  console.log(count, 'views decoded offline. Controls, native dimensions and 5 viewport widths passed.')
} finally {
  await browser.close()
}
