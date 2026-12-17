import { PerspectiveCamera, Vector3 } from 'three'
import { describe, expect, it } from 'vitest'

import { SOL_HOME_POSES } from '../scenes/solHomePresets.js'
import { CameraController } from './CameraController.js'
import {
  CAMERA_LIMITS,
  chartPose,
  faceStarPose,
  guideInterval,
  KM_PER_UNIT,
  lightTime,
  viewSpan,
} from './physicalScale.js'

const cases = [
  {
    name: 'Earth',
    up: 'z',
    pole: new Vector3(0, -0.398, 0.917).normalize(),
    radius: 6371,
    distance: 147e6,
    star: 695700,
  },
  { name: 'b', up: 'y', pole: new Vector3(0, 1, 0), radius: 7119, distance: 1.72e6, star: 82927 },
] as const

for (const { name, up, pole, radius, distance, star } of cases) {
  describe(name, () => {
    it.each([0.45, 1, 1.6, 2.3])('frames the star and planet at aspect %s throughout the orbit', (aspect) => {
      const camera = new PerspectiveCamera(50, aspect, 1e-5, 10_000)
      if (up === 'z') camera.up.set(0, 0, 1)
      for (let phase = 0; phase < 6; phase += 0.5) {
        const toStar = new Vector3(distance / KM_PER_UNIT, 0, 0).applyAxisAngle(pole, phase)
        const pose = faceStarPose(toStar, radius / KM_PER_UNIT, pole, 50, aspect, up)
        const controller = new CameraController(pose, { orbitUp: up, ...CAMERA_LIMITS })
        controller.applyToCamera(camera)
        camera.updateMatrixWorld()
        const depth = -pose.target.clone().applyMatrix4(camera.matrixWorldInverse).z
        expect(viewSpan(depth, 50, aspect) * KM_PER_UNIT).toBeCloseTo(30_000, 6)
        for (const [center, size] of [
          [pose.target, radius],
          [toStar, star],
        ] as const) {
          const projected = center.clone().project(camera)
          expect(Math.abs(projected.z)).toBeLessThan(1)
          const angularRadius = Math.asin(size / KM_PER_UNIT / camera.position.distanceTo(center))
          const v = center.clone().applyMatrix4(camera.matrixWorldInverse)
          const halfHeight = Math.tan((25 * Math.PI) / 180)
          expect(Math.abs(Math.atan2(v.x, -v.z)) + angularRadius).toBeLessThan(Math.atan(aspect * halfHeight))
          expect(Math.abs(Math.atan2(v.y, -v.z)) + angularRadius).toBeLessThan(Math.atan(halfHeight))
        }
      }
    })
  })
}

it('keeps the complete Earth home orientation when the Sun already fits', () => {
  const home = SOL_HOME_POSES.get('EARTH')!
  const sun = new Vector3(26.499, -132.757, -57.557)
  const pose = faceStarPose(sun, 0.006371, cases[0].pole, 50, 1.6, 'z', home)
  expect(pose).toEqual({ ...home, radius: pose.radius })
})

it.each([0.45, 1, 4 / 3, 1.6, 2.3])('keeps Earth centered and the Sun in frame at aspect %s', (aspect) => {
  const camera = new PerspectiveCamera(50, aspect, 1e-5, 10_000)
  camera.up.set(0, 0, 1)
  const home = SOL_HOME_POSES.get('EARTH')!
  // Check arrival and the opposite side of the orbit, when the Sun would be behind the home camera.
  for (const sign of [1, -1]) {
    const sun = new Vector3(26.499, -132.757, -57.557).multiplyScalar(sign)
    const pose = faceStarPose(sun, 0.006371, cases[0].pole, camera.fov, aspect, 'z', home)
    new CameraController(pose).applyToCamera(camera)
    camera.updateMatrixWorld()
    const earth = new Vector3().project(camera)
    expect(Math.hypot(earth.x, earth.y)).toBeLessThan(0.005)
    const depth = -new Vector3().applyMatrix4(camera.matrixWorldInverse).z
    expect(viewSpan(depth, camera.fov, aspect) * KM_PER_UNIT).toBeCloseTo(30_000, 6)
    const star = sun.project(camera)
    expect(Math.abs(star.z)).toBeLessThan(1)
    expect(Math.max(Math.abs(star.x), Math.abs(star.y))).toBeLessThan(0.93)
    expect(aspect < 1 ? star.y : -star.x).toBeGreaterThan(0.5)
  }
})

it('fits the Neptune orbit in portrait with the shared range', () => {
  const camera = new PerspectiveCamera(50, 0.43)
  const pose = chartPose(cases[0].pole, 4.55e9 * 2.5, camera, 'z')
  expect(pose.radius).toBeLessThan(CAMERA_LIMITS.maxRadius)
  expect(viewSpan(pose.radius, camera.fov, camera.aspect) * KM_PER_UNIT).toBeCloseTo(4.55e9 * 2.5)
})

it('keeps guide intervals readable at different physical scales', () => {
  expect([0.006, 24, 150, 6900].map((seconds) => lightTime(guideInterval(seconds)))).toEqual([
    '5 light-ms',
    '20 light-s',
    '2 light-min',
    '1 light-h',
  ])
})
