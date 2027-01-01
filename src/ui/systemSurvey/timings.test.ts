import { readFileSync } from 'node:fs'
import { spiceClients } from '@rybosome/tspice'
import { expect, it } from 'vitest'
import model from '../../../custom-kernels/trappist-1/model/model.json'
import pack from '../../../custom-kernels/trappist-1/pack.json'
import measured from '../../../custom-kernels/trappist-1/research/raw/agol-2021/T1_timings_20191203.txt?raw'
import kepler from '../../../custom-kernels/kepler-47/validation/transit-check.csv?raw'
import { systems } from './worlds.js'

// Verify the compact counts offline. A survey opened from Sol should never
// fetch another system's kernels or integrate an orbit in the browser.
function checkWindows(scene: keyof typeof systems, gaps: Record<string, number[]>) {
  const { worlds, overview } = systems[scene]
  const samples = worlds.map(({ letter }) => gaps[letter])
  expect(samples.map((values) => values.length)).toEqual(worlds.map((world) => world.timings.length))
  for (const { seconds, counts } of overview.check.windows) {
    expect(samples.map((values) => values.filter((gap) => gap <= seconds).length)).toEqual(counts)
  }
  const sorted = samples.flat().sort((a, b) => a - b)
  const mid = (sorted.length - 1) / 2
  return (sorted[Math.floor(mid)] + sorted[Math.ceil(mid)]) / 2
}

it('reproduces the TRAPPIST-1 timing windows from the released orbits', async () => {
  const { spice, dispose } = await spiceClients.toSync({ backend: 'wasm' })
  const gaps: Record<string, number[]> = {}
  const { j2000_jd, jd_offset, seconds_per_day } = model.time
  try {
    for (const path of pack.kernels) {
      spice.kit.loadKernel({ path, bytes: new Uint8Array(readFileSync('public/static/kernels/' + path)) })
    }
    for (const row of measured.trim().split(/\r?\n/)) {
      const [planet, , day] = row.split(',').map(Number)
      const body = pack.bodies[planet]
      const observed = (day - (j2000_jd - jd_offset)) * seconds_per_day
      let at = observed
      // The adopted orbits are edge-on. Find the near-side crossing of x = 0
      // in the host's frame, starting at the measured midpoint.
      for (let step = 0; ; step++) {
        const { position, velocity } = spice.kit.getState({
          target: body.name,
          observer: pack.bodies[0].name,
          frame: pack.frame.name,
          at,
        })
        if (position[2] <= 0 || step >= 6) throw new Error('Could not match transit ' + row)
        if (Math.abs(position[0]) < 0.0001) break
        at -= position[0] / velocity[0]
      }
      ;(gaps[body.modelBody] ??= []).push(Math.abs(at - observed))
    }
    expect(Math.round(checkWindows('trappist-1', gaps))).toBe(25)
  } finally {
    await dispose()
  }
})

it('counts Kepler-47 measurements with light travel time accounted for', () => {
  const [header, ...rows] = kepler
    .trim()
    .split(/\r?\n/)
    .map((line) => line.split(','))
  const minutes = header.indexOf('sky_min')
  const gaps: Record<string, number[]> = {}
  for (const row of rows) {
    if (row[minutes] === '') continue
    ;(gaps[row[0]] ??= []).push(Math.abs(Number(row[minutes])) * 60)
  }
  expect(Math.round(checkWindows('kepler-47', gaps) / 60)).toBe(9)
})
