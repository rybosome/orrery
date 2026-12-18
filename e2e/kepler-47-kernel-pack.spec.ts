import { readFileSync } from 'node:fs'

import { expect, test } from '@playwright/test'

import pack from '../custom-kernels/kepler-47/pack.json' with { type: 'json' }

const file = new URL('../custom-kernels/kepler-47/validation/epoch-checkpoints.csv', import.meta.url)
const checkpoints = readFileSync(file, 'utf8')
  .trim()
  .split('\n')
  .slice(1)
  .map((line) => {
    const [et, body, ...values] = line.split(',')
    return { at: Number(et), body, state: values.map(Number) }
  })

test('Kepler-47 worker resolves the binary, independent state checkpoints and barycentric guides', async ({ page }) => {
  await page.route('**/kernel-pack-probe', (route) =>
    route.fulfill({ contentType: 'text/html', body: '<!doctype html>' }),
  )
  await page.goto('/kernel-pack-probe')
  const result = await page.evaluate(
    async ({ pack, checkpoints }) => {
      const url = '/src/spice/createSpiceClient.ts'
      const { createSpiceClient }: typeof import('../src/spice/createSpiceClient.js') = await import(url)
      const sceneUrl = '/src/scenes/kepler47.ts'
      const { KEPLER47_SCENE: scene }: typeof import('../src/scenes/kepler47.js') = await import(sceneUrl)
      const client = await createSpiceClient(scene.kernelPack)
      const { kit, raw } = client.spice
      const { frame, observer } = scene.coordinates
      try {
        const start = await kit.utcToEt(scene.time.minUtc)
        const end = await kit.utcToEt(scene.time.maxUtc)
        const ids = await Promise.all(scene.bodies.map((b) => raw.bodn2c(String(b.body).toLowerCase())))
        const states = await Promise.all(
          checkpoints.map(async ({ at, body }) => {
            const id = pack.bodies.find((b) => b.modelBody === body)!.sceneId
            const target = scene.bodies.find((b) => b.id === id)!.body
            const state = await kit.getState({ target, at, observer, frame })
            return [...state.position, ...state.velocity]
          }),
        )
        const axes = Array.from((await kit.frameTransform(frame, 'J2000', start)).toColMajor())
        const gaps = []
        for (const body of scene.bodies) {
          const guide = body.orbitGuide!
          if (guide.center !== observer || guide.periodSec != null) throw new Error('Expected open barycentric guide')
          for (const first of [start, end - guide.spanSec]) {
            const samples = await Promise.all(
              Array.from({ length: 33 }, async (_, i) => {
                const at = first + (guide.spanSec * i) / 32
                return (await kit.getState({ target: body.body, observer: guide.center, frame, at })).position
              }),
            )
            if (!samples.every((p) => p.every(Number.isFinite))) throw new Error('Non-finite orbit guide')
            gaps.push(Math.hypot(...samples[0].map((v, i) => v - samples[32][i])))
          }
        }
        return { start, end, states, ids, axes, gaps }
      } finally {
        client.dispose()
      }
    },
    { pack, checkpoints },
  )
  expect(result.start).toBeCloseTo(295531266.18527824, 5)
  expect(result.end).toBeCloseTo(421502467.1853311, 5)
  expect(result.axes).toEqual([1, 0, 0, 0, 1, 0, 0, 0, 1])
  expect(result.ids).toEqual(pack.bodies.map(({ id }) => ({ found: true, code: id })))
  expect(result.ids[1]).not.toEqual(result.ids[2])
  expect(Math.min(...result.gaps)).toBeGreaterThan(100000)
  expect(result.states).toHaveLength(30)
  for (const [i, state] of result.states.entries()) {
    const diff = state.map((v, j) => v - checkpoints[i].state[j])
    expect(Math.hypot(...diff.slice(0, 3))).toBeLessThan(1)
    expect(Math.hypot(...diff.slice(3))).toBeLessThan(1e-5)
  }
})
