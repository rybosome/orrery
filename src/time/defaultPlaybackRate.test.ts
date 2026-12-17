import { describe, expect, it } from 'vitest'

import { SOL_SCENE } from '../scenes/sol.js'
import { TRAPPIST1_SCENE } from '../scenes/trappist1.js'
import { computeDefaultResumeRateSecPerSecForZoomSlider as resumeRate } from './defaultPlaybackRate.js'

describe('default playback rate', () => {
  it.each([SOL_SCENE, TRAPPIST1_SCENE])('uses one simulated hour per second in the $id overview', ({ time }) => {
    for (const zoom of [100 / 3, 60, 100, 1000]) {
      expect(resumeRate(zoom, time.resumeRates)).toBe(3600)
    }
    expect(time.rateLadder).toContain(3600)
    expect(time.rateLadder).toContain(86400)
  })
  it('preserves close-up rates and the threshold at a third of the slider', () => {
    for (const zoom of [-1, 0, 33, 100 / 3 - 1e-6]) {
      expect(resumeRate(zoom, SOL_SCENE.time.resumeRates)).toBe(3600)
      expect(resumeRate(zoom, TRAPPIST1_SCENE.time.resumeRates)).toBe(60)
    }
  })
})
