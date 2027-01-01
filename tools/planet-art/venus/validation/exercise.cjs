const assert = require('node:assert/strict')
const { run, keys, stations, encode, errors, warnings, save, meta, sameCamera, prefix } = require('./viewer.cjs')
const old = require('./old-focus.json')

run(async ({ p, open, close, tab, visit, select, snapshot, shot, settle, focus, page }) => {
  const has = (k) => !keys.length || keys.includes(k)
  const tilted = stations.tilted
  if (has('dates')) {
    for (const key of ['focus-j2000', 'focus-spring', 'tilted', 'focus-2026']) {
      const { doc } = stations[key]
      await visit(encode({ ...doc, focusBodyId: 'EARTH' }))
      await select('VENUS')
      const view = await shot('dates/' + key, doc)
      await p.mouse.move(600, 420)
      await p.mouse.down()
      await p.mouse.move(845, 550, { steps: 10 })
      await p.mouse.up()
      await p.waitForTimeout(500)
      const moved = await snapshot()
      assert(Math.abs(moved.doc.camera.yaw - doc.camera.yaw) > 0.02)
      if (key === 'tilted') {
        await visit(moved.link)
        await shot('dates/tilted-restored-orbit', moved.doc)
      }
      await p.keyboard.press('r')
      const reset = await shot('dates/' + key + '-reset', doc)
      assert.equal(reset.sha256, view.sha256)
    }
  }
  if (has('legacy')) {
    await visit(old.link)
    await shot('legacy/old-crescent', old.doc)
    for (const alias of [2, 299, 'VENUS']) {
      const { sceneId, focusBodyId, ...record } = old.doc
      const payload = encode({ ...record, v: 1, focusBody: alias })
        .split('/')
        .pop()
      const link = (alias === 2 ? '/' : '/s/') + payload
      await visit(link)
      const check = await shot('legacy/' + alias, old.doc)
      check.source = link
    }
  }
  if (has('mobile')) {
    await visit('/sol', [390, 844])
    await select('VENUS')
    const portrait = await shot('mobile/portrait')
    const check = (frame) => {
      const { width, height } = frame.canvas
      const ratio = (frame.doc.camera.radius * 1e6) / 6121.8
      const extent = height / Math.tan((frame.doc.scale.cameraFovDeg * Math.PI) / 360) / Math.sqrt(ratio ** 2 - 1)
      assert(Math.abs(extent / Math.min(width, height) - 0.76) < 1e-5)
      sameCamera(
        { ...frame.doc.camera, radius: stations['focus-j2000'].doc.camera.radius },
        stations['focus-j2000'].doc.camera,
      )
    }
    check(portrait)
    await p.setViewportSize({ width: 844, height: 390 })
    check(await shot('mobile/landscape'))
    await visit(portrait.link, [390, 844])
    await shot('mobile/restored', portrait.doc)
  }
  if (has('inspect')) {
    await visit(tilted.link)
    await settle(550)
    await p.locator('.sceneCanvas').click()
    const panel = p.getByRole('complementary', { name: 'Venus' })
    await panel.waitFor()
    await panel.getByRole('button', { name: 'Show advanced info' }).click()
    assert.equal(await panel.getByRole('button', { name: /Research & art|Field guide/ }).count(), 0)
    await p.getByRole('button', { name: 'Orrery help' }).click()
    const help = p.getByRole('dialog', { name: 'Orrery Help' })
    await help.getByText('Sources & credits', { exact: true }).click()
    await help.getByText('Venus · Into evening').click()
    await help.getByText(/Akatsuki ultraviolet/).waitFor()
    save('inspection/research.png', await p.screenshot())
    await help.getByRole('button', { name: 'Close help' }).click()
    await visit(
      encode({ ...tilted.doc, guides: { ...tilted.doc.guides, labelsEnabled: true, labelOcclusionEnabled: true } }),
    )
    await settle()
    meta.labels = await p.locator('.labelBox:visible').allInnerTexts()
    save('inspection/labels.png', await p.screenshot())
  }
  if (has('swaps')) {
    await visit(tilted.link)
    await settle(600)
    await open()
    await tab('GUIDES')
    const swaps = []
    for (const id of ['EARTH', 'VENUS', 'JUPITER', 'VENUS', 'SATURN', 'VENUS', 'MARS', 'VENUS']) {
      const t = Date.now()
      await focus.selectOption(id)
      swaps.push({ id, dispatchMs: Date.now() - t })
    }
    meta.swaps = swaps
    await close()
    await shot('swaps/refocused', tilted.doc, 800, 650)
  }
  if (has('scrub')) {
    await visit(tilted.link)
    // Compare the entire planet plus the surrounding sky. The expand button's
    // keyboard focus ring varies independently at the top left.
    await p.mouse.move(10, 10)
    const start = await shot('scrub/start', tilted.doc, 800)
    await open()
    await tab('TIME')
    const slider = p.locator('.playbackSlider')
    await slider.focus()
    meta.scrub = {}
    for (const key of ['Home', 'End', 'ArrowLeft']) {
      await slider.press(key)
      await p.waitForTimeout(450)
      meta.scrub[key] = Number(await slider.inputValue())
      save('scrub/' + key + '.png', await p.screenshot())
    }
    assert(meta.scrub.End - meta.scrub.Home > 3e9)
    await visit(start.link)
    await p.mouse.move(10, 10)
    const back = await shot('scrub/restored', start.doc, 800)
    assert.equal(back.cropSHA256, start.cropSHA256)
    await open()
    await tab('TIME')
    await p.getByTitle('Step forward 60s').click()
    await p.waitForTimeout(300)
    await p.getByTitle('Step back 60s').click()
    await close()
    await p.mouse.move(10, 10)
    const undo = await shot('scrub/roundtrip', start.doc, 800)
    assert.equal(undo.cropSHA256, start.cropSHA256)
  }
  assert.deepEqual(errors, [])
  if (has('failures')) {
    meta.failures = {}
    for (const [name, asset, count] of [
      ['startup-retry', 'optics-small.png', 1],
      ['startup-unavailable', 'weather-small.png', 2],
      ['detail-unavailable', 'optics.png', 1],
    ]) {
      const s = await page()
      let attempts = 0
      const begin = errors.length,
        marker = warnings.length
      await s.p.route('**' + prefix + '/' + asset, async (route) => {
        if (++attempts <= count) await route.fulfill({ status: 503, body: 'deliberate test failure' })
        else await route.continue()
      })
      await s.visit(tilted.link)
      await s.shot('failures/' + name, tilted.doc, 800, 600)
      if (name === 'detail-unavailable') {
        await s.select('EARTH')
        await s.settle()
        await s.select('VENUS')
        await s.shot('failures/detail-recovered', tilted.doc, 800, 600)
      }
      const expected = errors.splice(begin)
      assert(
        expected.every((e) => e.includes('503')),
        JSON.stringify(expected),
      )
      meta.failures[name] = { asset, count, attempts, expectedErrors: expected, warnings: warnings.slice(marker) }
      assert.equal(attempts, 2)
      await s.p.close()
    }
    const s = await page()
    await s.p.addInitScript(() => Object.defineProperty(navigator, 'deviceMemory', { value: 2 }))
    await s.visit(tilted.link)
    const low = await s.shot('failures/low-memory', tilted.doc, 800, 500)
    assert(low.textures.every((r) => r.path.includes('-small')))
    await s.p.close()
    assert.deepEqual(errors, [])
  }
}).catch((e) => {
  console.error(e)
  process.exitCode = 1
})
