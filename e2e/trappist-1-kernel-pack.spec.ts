import { readFileSync } from 'node:fs'

import { expect, test } from '@playwright/test'

import model from '../custom-kernels/trappist-1/model/model.json' with { type: 'json' }
import pack from '../custom-kernels/trappist-1/pack.json' with { type: 'json' }

const checkpointFile = new URL('../custom-kernels/trappist-1/validation/epoch-checkpoints.csv', import.meta.url)
const toEt = (date: number) => (date - (model.time.j2000_jd - model.time.jd_offset)) * model.time.seconds_per_day
const checkpoints = readFileSync(checkpointFile, 'utf8')
  .trim()
  .split('\n')
  .slice(1)
  .map((line) => {
    const [date, body, ...components] = line.split(',')
    return { at: toEt(Number(date)), body, state: components.map(Number) }
  })
const epoch = toEt(model.time.epoch_minus_offset_days)
const distance = (a: number[], b: number[]) => Math.hypot(...a.map((v, i) => v - b[i]))

test('TRAPPIST-1 release reads states, orbit-guide windows, and spin frames in the viewer WASM worker', async ({
  page,
}) => {
  // Isolate pack readback from the rendered scene's animation and WebGL work.
  await page.route('**/kernel-pack-probe', (route) =>
    route.fulfill({ contentType: 'text/html', body: '<!doctype html>' }),
  )
  await page.goto('/kernel-pack-probe')
  const result = await page.evaluate(
    async ({ pack, model, checkpoints, epoch }) => {
      const url = '/src/spice/createSpiceClient.ts'
      const { createSpiceClient }: typeof import('../src/spice/createSpiceClient.js') = await import(url)
      const sceneUrl = '/src/scenes/trappist1.ts'
      const { TRAPPIST1_SCENE: scene }: typeof import('../src/scenes/trappist1.js') = await import(sceneUrl)
      const client = await createSpiceClient(scene.kernelPack)
      const kit = client.spice.kit
      const { frame, observer: center } = scene.coordinates
      const host = scene.bodies.find((body) => body.id === scene.primaryLight.bodyId)!.body
      try {
        const start = await kit.utcToEt(scene.time.minUtc)
        const end = await kit.utcToEt(scene.time.maxUtc)
        const states = await Promise.all(
          checkpoints.map(async ({ body, at }) => {
            const target = scene.bodies.find((b) => b.id === body)!.body
            const state = await kit.getState({ target, observer: center, frame, at })
            return [...state.position, ...state.velocity]
          }),
        )
        let guideErrorKm = 0
        let guideErrorKmS = 0
        const rotations = []
        for (const planet of pack.bodies.slice(1)) {
          const period =
            model.spin.period_days[planet.modelBody as keyof typeof model.spin.period_days] * model.time.seconds_per_day
          // The viewer shifts a full guide inward at each playback boundary.
          for (const at of [start, start + period / 2, start + period, end - period, end - period / 2, end]) {
            const [relative, absolute, star] = await Promise.all([
              kit.getState({ target: planet.name, observer: host, frame, at }),
              kit.getState({ target: planet.name, observer: center, frame, at }),
              kit.getState({ target: host, observer: center, frame, at }),
            ])
            guideErrorKm = Math.max(
              guideErrorKm,
              Math.hypot(...relative.position.map((v, i) => v - (absolute.position[i] - star.position[i]))),
            )
            guideErrorKmS = Math.max(
              guideErrorKmS,
              Math.hypot(...relative.velocity.map((v, i) => v - (absolute.velocity[i] - star.velocity[i]))),
            )
          }
          for (const at of [epoch, epoch + period / 4, start, end]) {
            const matrix = await kit.frameTransform(planet.fixedFrame!, frame, at)
            rotations.push({ body: planet.modelBody, at, period, axes: Array.from(matrix.toColMajor()) })
          }
        }
        return { start, end, states, guideErrorKm, guideErrorKmS, rotations }
      } finally {
        client.dispose()
      }
    },
    { pack, model, checkpoints, epoch },
  )

  expect(Math.abs(result.start - toEt(model.playback.start_minus_offset_days))).toBeLessThan(1e-5)
  expect(Math.abs(result.end - toEt(model.playback.end_minus_offset_days))).toBeLessThan(1e-5)
  expect(result.states).toHaveLength(40)
  for (const [i, actual] of result.states.entries()) {
    const ref = checkpoints[i].state
    expect(distance(actual.slice(0, 3), ref.slice(0, 3))).toBeLessThan(1)
    expect(distance(actual.slice(3), ref.slice(3))).toBeLessThan(1e-5)
  }
  expect(result.guideErrorKm).toBeLessThan(1e-6)
  expect(result.guideErrorKmS).toBeLessThan(1e-9)

  const epochState = (body: string) => checkpoints.find((c) => c.body === body && c.at === epoch)!.state
  const star = epochState('star')
  for (const { body, at, period, axes } of result.rotations) {
    const planet = epochState(body)
    const phase = Math.atan2(star[2] - planet[2], star[0] - planet[0]) - (2 * Math.PI * (at - epoch)) / period
    // The pole is +Y. A positive turn carries model +X toward model -Z.
    const x = Math.cos(phase),
      z = Math.sin(phase)
    expect(distance(axes, [x, 0, z, z, 0, -x, 0, 1, 0])).toBeLessThan(1e-8)
  }
})
