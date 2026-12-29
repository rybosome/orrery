const assert = require('node:assert/strict')
const { run, keys, before, meta, stations, encode, decode, errors } = require('./viewer.cjs')
const saturn = require('../../saturn/stations.json').stations

run(async ({ p, visit, select, snapshot, settle, shot }) => {
  const groups = new Set(keys.length ? keys : ['focus', 'stations', 'protected'])
  if (groups.has('focus')) {
    await visit('/sol')
    await shot('opening')
    await select('VENUS')
    await shot('focus', before ? null : stations['focus-j2000'].doc, 800)
  }
  if (groups.has('stations') || keys.some((k) => k in stations)) {
    for (const [name, s] of Object.entries(stations)) {
      if (!groups.has('stations') && !groups.has(name)) continue
      await visit(s.link, s.viewportPx)
      const f = await shot('sol/' + name, s.doc, 800)
      assert.deepEqual([f.canvas.width, f.canvas.height], s.canvasPx)
    }
  }
  if (groups.has('protected')) {
    const scenes = {
      sol: ['EARTH', 'MERCURY', 'MARS', 'MOON', 'JUPITER', 'SATURN', 'URANUS', 'NEPTUNE'],
      'trappist-1': ['b', 'c', 'd', 'e', 'f', 'g', 'h'],
      'kepler-47': ['planet-b', 'planet-d', 'planet-c'],
    }
    for (const [scene, ids] of Object.entries(scenes)) {
      await visit('/' + scene)
      for (const [i, id] of ids.entries()) {
        if (i) await select(id)
        await settle(350)
        const { doc } = await snapshot()
        assert.equal(doc.focusBodyId, id)
        doc.system.animatedSky = false
        await visit(encode(doc))
        await shot('protected/' + scene + '-' + id, doc, 0, 650)
      }
    }
    for (const name of ['focus', 'edge', 'unlit', 'encke']) {
      const s = saturn[name],
        doc = decode(s.link)
      doc.system.animatedSky = false
      await visit(
        encode(doc),
        s.solCanvasPx.map((x) => x + 34),
      )
      await shot('protected/saturn-' + name, doc, 0, 650)
    }
  }
  assert.deepEqual(errors, [])
}).catch((e) => {
  console.error(e)
  process.exitCode = 1
})
