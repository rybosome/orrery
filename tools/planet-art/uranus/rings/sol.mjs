// Run at the repository root. Only the local Vite server exposes this camera.
import assert from 'node:assert/strict'
import { readFileSync, writeFileSync } from 'node:fs'
import { join } from 'node:path'
import { chromium } from '@playwright/test'
import { deflateSync } from 'fflate'
import { PNG } from 'pngjs'
import { createServer } from 'vite'

const json = (name) => JSON.parse(readFileSync(new URL(name, import.meta.url)))
const views = json('studio/views.json')
const { sequence } = json('M.json')
const { common, staticSky, skySeconds, stripColumn, stripRows } = json('sol.json')
const output = process.argv[2]
const server = await createServer({
  cacheDir: 'node_modules/.vite-uranus-review',
  server: { host: '127.0.0.1', port: 0, watch: null, open: false, cors: false },
  plugins: [
    {
      name: 'registered-uranus-camera',
      enforce: 'pre',
      transform(code, id) {
        if (!id.endsWith('/renderer/createThreeRuntime.ts')) return
        const update = 'skydome?.setTimeSeconds(timeSec)'
        assert(code.includes(update))
        return code.replace(
          update,
          `
        skydome?.setTimeSeconds(${skySeconds})
        if (window.studio?.camera !== camera) window.studio = { camera, canvas, scene, renderOnce, THREE }
      `,
        )
      },
    },
  ],
})
let browser
try {
  await server.listen()
  browser = await chromium.launch({ args: process.platform === 'darwin' ? ['--use-angle=metal'] : [] })
  const page = await browser.newPage({
    viewport: views.arrival.original,
    deviceScaleFactor: 1,
    reducedMotion: 'reduce',
  })
  const errors = []
  page.on('pageerror', (error) => errors.push(error.message))
  page.on('console', (msg) => {
    if (msg.type() === 'error') errors.push(msg.text())
  })

  async function restore(name) {
    const { settings, report } = views[name]
    const snapshot = {
      ...common,
      ...settings,
      player: { ...common.player, etSec: report.et },
      system: { ...common.system, animatedSky: !staticSky.includes(name) },
    }
    const encoded = Buffer.from(deflateSync(Buffer.from(JSON.stringify(snapshot)), { level: 9 })).toString('base64url')
    await page.goto(new URL('/sol/s/' + encoded, server.resolvedUrls.local[0]).href)
    await page.getByRole('button', { name: 'Expand controls' }).waitFor()
    await page.waitForFunction(() => {
      const level = window.studio?.scene.getObjectByName('Uranus rings')?.parent.userData.mapLevel
      return level && level !== 'preview'
    })
    await page.evaluate(() => {
      const s = window.studio
      s.initial = s.camera.clone()
      s.globe = s.scene.getObjectByName('Uranus rings').parent
    })
  }

  // Detail cameras are offset projections at J2000. The descent instead
  // rotates the arrival position and attitude together toward the pole.
  async function draw(pose) {
    const data = await page.evaluate((p) => {
      const { camera, initial, globe, THREE, canvas, renderOnce } = window.studio
      const rad = Math.PI / 180
      camera.copy(initial)
      if (p.orbit !== undefined) {
        const pole = new THREE.Vector3(0, 0, 1).applyQuaternion(globe.quaternion)
        const axis = initial.position.clone().cross(pole).normalize()
        const q = new THREE.Quaternion().setFromAxisAngle(axis, p.orbit * rad)
        camera.position.applyQuaternion(q)
        camera.quaternion.premultiply(q)
      } else {
        const lon = rad * p.lon,
          lat = rad * p.lat
        camera.position
          .set(Math.cos(lon) * Math.cos(lat), Math.sin(lon) * Math.cos(lat), Math.sin(lat))
          .multiplyScalar(p.dist * 25559e-6)
          .applyQuaternion(globe.quaternion)
        camera.up.set(0, 0, 1).applyQuaternion(globe.quaternion)
        camera.lookAt(0, 0, 0)
        camera.rotateZ(-rad * p.roll)
        camera.fov = p.fov
        camera.setViewOffset(canvas.width, canvas.height, p.x, p.y, canvas.width, canvas.height)
      }
      camera.updateProjectionMatrix()
      renderOnce()
      return canvas.toDataURL().split(',')[1]
    }, pose)
    return Buffer.from(data, 'base64')
  }

  const save = (name, png) => {
    if (output) writeFileSync(join(output, name + '.png'), png, { flag: 'wx' })
  }
  for (const id of sequence) {
    const shot = views[id]
    if (shot.viewer !== 'sol' && shot.viewer !== 'detail') continue
    const detail = shot.viewer === 'detail'
    await restore(detail ? 'cross' : id)
    const frame = detail ? await draw(shot.pose) : await page.screenshot()
    save(id, frame)
    const ref = PNG.sync.read(
      readFileSync(new URL('../../../../docs/planet-art/uranus/rings/' + id + '.png', import.meta.url)),
    )
    const actual = PNG.sync.read(frame)
    assert.deepEqual([actual.width, actual.height], [ref.width, ref.height])
    // Ignore the border and controls in full page captures. Keep the entire
    // off-axis canvas, including both sides of the limb.
    let peak = 0,
      changed = 0
    const inset = detail ? 0 : 18
    for (let y = inset; y < ref.height - inset; y++)
      for (let x = inset; x < ref.width - inset; x++) {
        if (!detail && x < 210 && y < 96) continue
        const k = 4 * (y * ref.width + x)
        for (let j = k; j < k + 3; j++) {
          const delta = Math.abs(actual.data[j] - ref.data[j])
          if (delta) changed++
          peak = Math.max(peak, delta)
        }
      }
    console.log(id, changed, 'changed RGB channels, peak', peak)
    assert(peak <= 5, id + ' differs from M')
  }

  await restore(views.orbit.base)
  assert.equal(views.orbit.frames, stripRows.length)
  let worst = 0
  for (const [i, [first, ...reference]] of stripRows.entries()) {
    const t = i / (stripRows.length - 1)
    const orbit = (views.orbit.sweepDegrees * (1 - Math.cos(Math.PI * t))) / 2
    const frame = await draw({ orbit })
    save('descent-' + String(i).padStart(3, '0'), frame)
    const { data, width } = PNG.sync.read(frame)
    for (const [j, green] of reference.entries()) {
      const sample = data[((first + j) * width + stripColumn) * 4 + 1]
      worst = Math.max(worst, Math.abs(sample - green))
    }
  }
  console.log(stripRows.length, 'descent frames, peak green error at the upper arc', worst)
  assert(worst <= 2)
  assert.deepEqual(errors, [])
} finally {
  await browser?.close()
  await server.close()
}
