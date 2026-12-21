// Run against vite preview or an accessible Pages deployment. No app test flags.
import { chromium } from '@playwright/test'
import { readFileSync, writeFileSync, mkdirSync } from 'node:fs'
import { deflateRawSync, inflateRawSync } from 'node:zlib'
import assert from 'node:assert/strict'
import { Vector3, Quaternion, Matrix4, Euler } from 'three'
import { PNG } from 'pngjs'

const [base, dir, mode] = process.argv.slice(2)
mkdirSync(dir, { recursive: true })
const notes = readFileSync('custom-kernels/kepler-47/README.md', 'utf8')
const link = (key) =>
  new URL(
    notes
      .split('\n')
      .find((s) => s.startsWith('[' + key + ']: '))
      .split(' ')[1],
  ).pathname
const decode = (uri) => JSON.parse(inflateRawSync(Buffer.from(uri.split('/').pop(), 'base64url')))
const encode = (obj) => '/kepler-47/s/' + deflateRawSync(JSON.stringify(obj)).toString('base64url')
const day = link('collar')
function pose(distance, lon = 0, lat = 0, hours = 0) {
  const view = decode(day)
  const c = view.camera
  c.radius = distance * 0.029658165
  if (lon || lat) {
    const z = new Vector3(0, -0.99997721, 0.00675069).normalize()
    const east = z
      .clone()
      .cross(new Vector3(2.612043403285415, -0.02215364889482737, 1.4624774043436))
      .normalize()
    const v = east
      .clone()
      .cross(z)
      .applyAxisAngle(z, (lon * Math.PI) / 180)
    v.applyAxisAngle(v.clone().cross(z).normalize(), (lat * Math.PI) / 180)
    c.yaw = Math.atan2(-v.z, v.x)
    c.pitch = Math.asin(v.y)
  }
  view.player.etSec += 3600 * hours
  return encode(view)
}

// Hold the viewpoint relative to the rotating tips when moving the key.
// Reconstruct the same YXZ offsets used by CameraController.stateFromPose.
function skim(lon, lat, tx, ty, hours = 0) {
  lon += hours * 20
  tx += hours * 20
  const v = decode(pose(1.29, lon, lat, hours))
  v.scale.cameraFovDeg = 30
  const point = (x, y) => {
    const c = decode(pose(1, x, y)).camera
    return new Vector3(Math.cos(c.pitch) * Math.cos(c.yaw), Math.sin(c.pitch), -Math.cos(c.pitch) * Math.sin(c.yaw))
  }
  const up = point(lon, lat),
    eye = up.clone().multiplyScalar(1.29)
  const baseQ = new Quaternion().setFromRotationMatrix(new Matrix4().lookAt(eye, new Vector3(), new Vector3(0, 1, 0)))
  const q = new Quaternion().setFromRotationMatrix(new Matrix4().lookAt(eye, point(tx, ty), up))
  const e = new Euler().setFromQuaternion(baseQ.invert().multiply(q), 'YXZ')
  Object.assign(v.camera, { lookPitch: e.x, lookYaw: e.y, lookRoll: e.z })
  return encode(v)
}

const browser = await chromium.launch({ args: process.platform === 'darwin' ? ['--use-angle=metal'] : [] })
const entries = {},
  errors = []
const viewport = { width: 1440, height: 900 }
const open = async (phone = false) => {
  const page = await browser.newPage({ viewport: phone ? { width: 390, height: 844 } : viewport })
  page.on('pageerror', (e) => errors.push(e.message))
  page.on('console', (msg) => {
    if (msg.type() === 'error' && !msg.text().includes('Failed to load resource')) errors.push(msg.text())
  })
  return page
}
const button = (page, name) => page.getByRole('button', { name })
async function snap(page, name, path, wait = 1200) {
  if (path) {
    const res = await page.goto(base + path)
    assert.equal(res.status(), 200)
  }
  await button(page, 'Expand controls').waitFor()
  await page.mouse.move(0, 0)
  await page.waitForTimeout(wait)
  let pixels = PNG.sync.read(await page.screenshot({ path: dir + '/' + name + '.png' }))
  const maps = await page.evaluate(() =>
    performance
      .getEntriesByType('resource')
      .filter((e) => e.name.includes('kepler-47c-'))
      .map((e) => [new URL(e.name).pathname, e.transferSize, Math.round(e.responseEnd)]),
  )
  entries[name] = { path: new URL(page.url()).pathname, maps }
  console.log(name, maps.map((m) => m[0].split('/').pop()).join(' '))
  return pixels
}
function diff(a, b, radius) {
  let max = 0,
    total = 0,
    count = 0
  for (let y = 0; y < a.height; y++)
    for (let x = 0; x < a.width; x++) {
      if (Math.hypot(x - a.width / 2, y - a.height / 2) > radius) continue
      for (let c = 0; c < 3; c++) {
        const i = (a.width * y + x) * 4 + c
        const delta = Math.abs(a.data[i] - b.data[i])
        max = Math.max(max, delta)
        total += delta
        count++
      }
    }
  return { max, mean: total / count }
}
try {
  const page = await open()
  const original = await snap(page, 'desktop-daylight', day, 2100)
  await snap(page, 'tips', pose(1.16, 12, 20), 1800)
  await snap(page, 'approach', pose(1.89))
  const arrival = await open()
  await snap(arrival, 'desktop-arrival', '/kepler-47', 1900)
  await arrival.close()
  await snap(page, 'distance', pose(12.42))
  await snap(page, 'matched', pose(4.3))
  await snap(page, 'along', skim(-8, 14, 8, 21.3))
  await snap(page, 'across', skim(7, 3, 11.5, 18.2))
  await snap(page, 'raking', skim(7, 3, 11.5, 18.2, -2))
  await snap(page, 'gap', pose(1.45, 12, 20))
  if (mode !== 'short') {
    const urls = (name) => entries[name].maps.map(([path]) => path)
    assert.equal(urls('desktop-arrival').filter((path) => path.includes('/mips/')).length, 2)
    assert.equal(urls('desktop-arrival').length, 2)
    assert.equal(urls('desktop-daylight').length, 4)
    assert.ok(urls('tips').some((path) => path.endsWith('-crossing.png')))
    await snap(page, 'earlier', pose(3, 0, 0, -2))
    await snap(page, 'later', pose(3, 0, 0, 2))
    await snap(page, 'seam', pose(3, 0, 0, 9))
    await snap(page, 'return', day)
    await page.reload()
    const reload = await snap(page, 'reload')
    entries.reload.difference = diff(original, reload, 300)
    assert.ok(entries.reload.difference.mean < 1)
    const phone = await open(true)
    await snap(phone, 'narrow-arrival', '/kepler-47')
    const portrait = await snap(phone, 'narrow-daylight', link('collar-phone'))
    await phone.reload()
    entries.phoneDiff = diff(portrait, await snap(phone, 'narrow-reload'), 132)
    assert.ok(entries.phoneDiff.mean < 1)
    await phone.close()
    await snap(page, 'b-daylight', link('daylight'))
    await snap(page, 'd-daylight', link('bend'))
    await snap(page, 'far', pose(3, 164, 0))
    await snap(page, 'north-pole', pose(3, 0, 86))
    await snap(page, 'south-pole', pose(3, 0, -86))
    await snap(page, 'crescent', pose(3, -93, 0))
    for (const [id, x, y] of [
      ['west', -4, 20],
      ['east', 28, 20],
      ['south', 12, 12],
      ['north', 12, 28],
    ]) {
      await snap(page, 'join-' + id, pose(1.19, x, y))
    }
    const tab = (name) => page.getByRole('tab', { name, exact: true }).click()
    const expand = () => button(page, 'Expand controls').click()
    const close = () => button(page, 'Collapse controls').click()
    const saved = async () => {
      await tab('SYSTEM')
      await button(page, /Create snapshot URL/).click()
      return decode(await page.locator('.advancedSnapshotUrlValue').innerText())
    }
    await snap(page, 'before-focus', day)
    await expand()
    await tab('GUIDES')
    const focus = page.getByRole('combobox', { name: 'Focus' })
    await focus.selectOption('star-b')
    await page.waitForTimeout(1100)
    assert.equal((await saved()).focusBodyId, 'star-b')
    await tab('GUIDES')
    await focus.selectOption('planet-c')
    await page.waitForTimeout(1100)
    const roundtrip = await saved()
    assert.equal(roundtrip.focusBodyId, 'planet-c')
    assert.equal(roundtrip.player.etSec, decode(day).player.etSec)
    entries.afterFocus = roundtrip.camera
    await close()
    entries.focusDiff = diff(original, await snap(page, 'after-focus'), 370)
    assert.ok(entries.focusDiff.mean < 1)
    await snap(page, 'before-steps', day)
    await expand()
    await tab('TIME')
    for (const label of ['Step forward 60s', 'Step back 60s']) {
      await page.getByTitle(label, { exact: true }).click()
      await page.waitForTimeout(450)
    }
    await close()
    const stepped = await snap(page, 'back-at-epoch')
    entries.stepDiff = diff(stepped, original, 300)
    assert.ok(entries.stepDiff.mean < 1)
    await expand()
    for (const direction of ['Forward', 'Reverse']) {
      await tab('TIME')
      await page.getByTitle(direction + ' direction').click()
      await page.waitForTimeout(direction === 'Forward' ? 700 : 1700)
      await page.getByTitle('Pause', { exact: true }).click()
      const state = await saved()
      entries[direction] = state.player.etSec
      await close()
      await snap(page, 'play-' + direction)
      await expand()
    }
    assert.ok(entries.Forward > decode(day).player.etSec && entries.Reverse < entries.Forward)
    for (const [name, match] of [
      ['startup-failure', '/mips/kepler-47c-2048-optics.png.png'],
      ['detail-failure', '/planets/kepler-47c-2048-optics.png'],
      ['inset-failure', '/planets/kepler-47c-crossing.png'],
      ['delayed', '/planets/kepler-47c-2048-optics.png'],
    ]) {
      const test = await open()
      let release,
        requested = false
      const gate = new Promise((resolve) => {
        release = resolve
      })
      await test.route('**/*' + match, async (route) => {
        requested = true
        if (name === 'delayed') {
          await gate
          await route.continue()
        } else await route.abort()
      })
      const first = await snap(test, name, name === 'inset-failure' ? pose(1.16, 12, 20) : day, 1700)
      assert.ok(requested, 'must intercept ' + name)
      if (name === 'delayed') {
        release()
        const second = await snap(test, 'resumed', undefined, 1600)
        entries.pendingDiff = diff(first, original, 300)
        entries.resumedDiff = diff(second, original, 300)
        assert.ok(entries.pendingDiff.mean > 0 && entries.resumedDiff.mean < 0.1)
      }
      await test.close()
    }
  }
  assert.deepEqual(errors, [])
} finally {
  writeFileSync(dir + '/captures.json', JSON.stringify({ entries, errors }, null, 2))
  await browser.close()
}
