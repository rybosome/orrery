// Instrument a separate verification context. The review stills use an uninstrumented browser.
const assert = require('node:assert/strict')
const { run, keys, stations, encode, errors, save, json, meta, sameCamera } = require('./viewer.cjs')
function watch() {
  const gl = WebGL2RenderingContext.prototype,
    body = new WeakSet(),
    images = new WeakMap()
  const log = (window.observation = { uploads: [], deleted: [], draws: [] })
  let current, texture
  for (const key of [
    'texImage2D',
    'texSubImage2D',
    'getUniformLocation',
    'useProgram',
    'drawElements',
    'bindTexture',
    'deleteTexture',
  ]) {
    const original = gl[key]
    gl[key] = function (...args) {
      if (key === 'getUniformLocation' && args[1] === 'weather') body.add(args[0])
      if (key === 'useProgram') current = args[0]
      if (key === 'drawElements' && body.has(current)) log.draws.push(performance.now())
      if (key === 'bindTexture' && args[0] === this.TEXTURE_2D) texture = args[1]
      if (key === 'deleteTexture' && images.has(args[0]))
        log.deleted.push({ ms: performance.now(), name: images.get(args[0]) })
      const img = args.at(-1)
      if (key.startsWith('tex') && img?.src?.includes('/planets/venus/')) {
        const name = img.src.split('/').pop()
        images.set(texture, name)
        log.uploads.push({
          ms: performance.now(),
          name,
          w: img.width,
          h: img.height,
          rgba8MipBytes: Math.floor((img.width * img.height * 4 * 4) / 3),
        })
      }
      return original.apply(this, args)
    }
  }
}
function stats(ms) {
  const intervals = ms
    .slice(1)
    .map((v, i) => v - ms[i])
    .sort((a, b) => a - b)
  const pick = (p) => intervals[Math.floor(intervals.length * p)]
  return {
    draws: ms.length,
    elapsedMs: ms.at(-1) - ms[0],
    p50Ms: pick(0.5),
    p95Ms: pick(0.95),
    maxMs: intervals.at(-1),
  }
}
run(async ({ p, visit, settle, shot, open, close, tab, select }) => {
  const tilted = stations.tilted,
    measure = () => p.evaluate(() => window.observation)
  await p.addInitScript(watch)
  const fullFrame = (since = 0) =>
    p.waitForFunction(
      (start) => {
        const { uploads, draws } = window.observation
        const full = uploads.filter((u) => u.ms >= start && !u.name.includes('-small'))
        return full.length >= 2 && draws.at(-1) >= full.at(-1).ms
      },
      since,
      { timeout: 60000 },
    )
  if (!keys.length || keys.includes('load')) {
    await visit(tilted.link)
    await fullFrame()
    await settle(800)
    const cold = await measure()
    const resources = await p.evaluate(() =>
      performance
        .getEntriesByType('resource')
        .filter((k) => k.name.includes('/planets/venus/'))
        .map((k) => ({
          name: k.name.split('/').pop(),
          startMs: k.startTime,
          finishMs: k.responseEnd,
          bytes: k.transferSize,
        })),
    )
    const firstDraw = (label) =>
      cold.draws.find(
        (ms) => ms >= Math.max(...cold.uploads.filter((e) => e.name.includes('-small') === label).map((e) => e.ms)),
      )
    meta.startup = { cold, firstDrawMs: firstDraw(true), fullDrawMs: firstDraw(false), resources }
    console.log('first, full', meta.startup.firstDrawMs, meta.startup.fullDrawMs)
    assert(cold.draws.length > 0 && cold.uploads.length >= 4)
    await select('EARTH')
    await settle(400)
    const start = await p.evaluate(() => performance.now())
    await select('VENUS')
    await fullFrame(start)
    await settle(650)
    const after = await measure()
    meta.refocus = { ...after, start }
    const complete = after.uploads.filter((e) => e.ms >= start && !e.name.includes('-small'))
    assert(complete.length >= 2)
    meta.refocus.msToFullDraw = after.draws.find((ms) => ms >= complete.at(-1).ms) - start
    assert(after.deleted.length >= 2)
    meta.decode = await p.evaluate(async () => {
      const decode = []
      for (const u of performance
        .getEntriesByType('resource')
        .filter((k) => k.name.includes('/planets/venus/'))
        .slice(0, 4)) {
        const body = await (await fetch(u.name)).blob()
        const start = performance.now()
        const img = await createImageBitmap(body, { colorSpaceConversion: 'none' })
        decode.push({
          name: u.name.split('/').pop(),
          ms: performance.now() - start,
          width: img.width,
          height: img.height,
        })
        img.close()
      }
      return decode
    })
  }
  if (keys.includes('cadence')) {
    const doc = structuredClone(tilted.doc)
    Object.assign(doc.player, { playing: true, rateSecPerSec: 60, direction: 'forward' })
    await visit(encode(doc))
    await fullFrame()
    await settle(500)
    const samples = await p.evaluate(
      () =>
        new Promise((resolve) => {
          const frames = []
          const loop = () => {
            const now = performance.now()
            frames.push([now, window.observation.draws.length])
            if (now - frames[0][0] >= 6000) resolve(frames)
            else requestAnimationFrame(loop)
          }
          requestAnimationFrame(loop)
        }),
    )
    meta.cadence = { samples, stats: stats(samples.map((pair) => pair[0])) }
    console.log('animation callbacks', meta.cadence.stats)
  }
  if (!keys.length || keys.includes('clock')) {
    const doc = structuredClone(tilted.doc)
    Object.assign(doc.player, { playing: true, rateSecPerSec: 60, direction: 'forward' })
    await visit(encode(doc))
    await settle(600)
    await open()
    await tab('TIME')
    await p.getByTitle('Pause').waitFor()
    const sample = () =>
      p.evaluate(() => ({
        ms: performance.now(),
        et: parseFloat(document.querySelectorAll('.playbackTimeValue')[1].textContent),
        rate: document.querySelector('.playbackRateValue').textContent,
      }))
    const start = await sample()
    assert.equal(start.rate, '1m/s')
    const series = [start]
    save('live/start.png', await p.screenshot())
    for (let i = 1; i <= 12; i++) {
      const now = await sample()
      await p.waitForTimeout(Math.max(1, start.ms + 5000 * i - now.ms - 4))
      series.push(await sample())
      if (i === 6) save('live/middle.png', await p.screenshot())
    }
    const end = series.at(-1)
    save('live/end.png', await p.screenshot())
    const { draws } = await measure()
    json('live/draw-times.json', draws)
    meta.clock = {
      series,
      elapsedSec: (end.ms - start.ms) / 1000,
      simulatedSec: end.et - start.et,
      drawIntervals: stats(draws.filter((t) => t >= start.ms && t <= end.ms)),
    }
    console.log('minute', meta.clock)
    await p.getByTitle('Reverse direction').click()
    const r0 = await sample()
    await p.waitForTimeout(2100)
    const r1 = await sample()
    assert(r1.et < r0.et)
    await p.getByTitle('Pause').click()
    await close()
    await p.mouse.move(10, 10)
    const paused = await shot('live/paused', undefined, 800)
    sameCamera(paused.doc.camera, tilted.doc.camera)
    meta.clock.reverse = [r0, r1]
    await visit(paused.link)
    await p.mouse.move(10, 10)
    const restored = await shot('live/paused-restored', paused.doc, 800)
    assert.equal(paused.cropSHA256, restored.cropSHA256)
    for (const [key, time] of [
      ['start', start.et],
      ['end', end.et],
    ]) {
      const frame = structuredClone(tilted.doc)
      frame.player.etSec = time
      await visit(encode(frame))
      await shot('live/fixed-' + key, frame, 800)
    }
  }
  assert.deepEqual(errors, [])
}).catch((e) => {
  console.error(e)
  process.exitCode = 1
})
