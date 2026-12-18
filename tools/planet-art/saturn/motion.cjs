const { chromium } = require('@playwright/test'),
  fs = require('fs'),
  { join } = require('path'),
  assert = require('assert/strict')
const [directory, mode = 'passage'] = process.argv.slice(2),
  port = Number(process.env.PORT || 4410)
assert(directory && ['passage', 'season', 'edge'].includes(mode), 'Usage: node motion.cjs OUTPUT [passage|season|edge]')
const out = join(directory, mode)
const data = JSON.parse(fs.readFileSync(join(directory, 'motion.json'), 'utf8')),
  poses = require('./stations.json').stations
const errors = []
;(async () => {
  const b = await chromium.launch({
    args: [
      '--use-angle=' + (process.env.ANGLE || (process.platform === 'darwin' ? 'metal' : 'swiftshader')),
      '--enable-unsafe-swiftshader',
    ],
  })
  const page = await b.newPage({
    viewport: { width: 1248, height: 726 },
    deviceScaleFactor: 1,
  })
  page.on('pageerror', (e) => errors.push(String(e)))
  page.on('console', (m) => {
    if (m.type() === 'error') errors.push(m.text())
  })
  try {
    fs.mkdirSync(out, { recursive: true })
    await page.goto('http://127.0.0.1:' + (port + 3) + '/src/planet-preview/body.html?view=review')
    await page.waitForSelector('body[data-state="ready"]')
    const log = []
    const frames = mode === 'passage' ? data.frames : Array.from({ length: 181 }, (_, i) => ({ index: i }))
    for (const { index, station } of frames) {
      let v
      if (mode === 'passage') {
        const [w, h, n, f, offsetX, offsetY, longitude, latitude, distance, sunLongitude, sunLatitude, roll] = station
        v = {
          offsetX,
          offsetY,
          longitude,
          latitude,
          distance,
          sunLongitude,
          sunLatitude,
          roll,
          fov: (360 / Math.PI) * Math.atan((0.5 * h) / f),
        }
      } else if (mode === 'season') {
        v = {
          ...poses['dec-north'].preview,
          sunLatitude: 26.73 * Math.cos((index * Math.PI) / 180),
        }
      } else {
        v = { ...poses.above.preview, latitude: 1.8 - index * 0.02 }
      }
      const { info, image } = await page.evaluate((v) => {
        const info = window.planetPreview.setView(v)
        return {
          info,
          image: document.querySelector('canvas').toDataURL().split(',')[1],
        }
      }, v)
      assert.equal(info.width, 1248)
      assert.equal(info.height, 726)
      if (mode !== 'season') for (const [i, p] of info.light.entries()) assert(Math.abs(data.sun[i] - p) < 1e-10)
      fs.writeFileSync(join(out, String(index).padStart(3, '0') + '.png'), Buffer.from(image, 'base64'))
      log.push(info)
      if (index % 90 === 0) console.log(mode, index)
    }
    fs.writeFileSync(join(out, 'poses.json'), JSON.stringify({ log, errors }, null, 2))
    assert.deepEqual(errors, [])
  } finally {
    await b.close()
  }
})()
