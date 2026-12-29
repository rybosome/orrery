import * as THREE from 'three'
import { describe, expect, test } from 'vitest'

import { CameraController } from '../../controls/CameraController.js'
import { CAMERA_LIMITS, KM_PER_UNIT } from '../../controls/physicalScale.js'
import { SOL_SCENE } from '../../scenes/sol.js'
import { VENUS_CLOUD_RADIUS_KM } from '../../scenes/venus.js'
import {
  bodyFixedFocusPose,
  daylightFocusPose,
  shouldAutoZoomOnFocusChange,
  surfaceViewDistance,
} from './focusAutoZoom.js'

describe('daylight portraits', () => {
  test('matches the approved Venus observer and screen north at the UVI epoch', () => {
    const venus = SOL_SCENE.bodies.find((body) => body.id === 'VENUS')!
    const radiusWorld = VENUS_CLOUD_RADIUS_KM / KM_PER_UNIT
    // Geometric Sun in IAU_VENUS at 2016-12-23T10:14:45.184Z, from the v1 SPICE register.
    const toStar = new THREE.Vector3(-55631752.28540645, -92873225.77600434, 1853985.5951656867)
    const pole = new THREE.Vector3(0, 0, 1)
    const pose = daylightFocusPose({
      toStar,
      pole,
      phaseDeg: venus.daylightPhaseDeg!,
      northDeg: venus.daylightNorthDeg,
      radiusWorld,
      ringRadiusWorld: 0,
      fovDeg: 50,
      aspect: 1406 / 926,
      orbitUp: 'z',
    })
    expect(pose.radius * KM_PER_UNIT).toBeCloseTo(18326.691555, 5)
    expect(THREE.MathUtils.radToDeg(pose.yaw) + 360).toBeCloseTo(202.19515018, 7)
    expect(THREE.MathUtils.radToDeg(pose.pitch)).toBeCloseTo(17.96289593, 7)
    expect(THREE.MathUtils.radToDeg(pose.lookRoll)).toBeCloseTo(-21, 8)
  })

  test.each([-3, 0, 3])('keeps north 21° left and sunlight horizontal at subsolar latitude %s°', (latitude) => {
    const pole = new THREE.Vector3(0.2, -0.5, 0.8).normalize()
    const toStar = new THREE.Vector3(1, 0, 0).projectOnPlane(pole).normalize()
    toStar.addScaledVector(pole, Math.tan(THREE.MathUtils.degToRad(latitude)))
    const pose = daylightFocusPose({
      toStar,
      pole,
      phaseDeg: 40,
      northDeg: -21,
      radiusWorld: VENUS_CLOUD_RADIUS_KM / KM_PER_UNIT,
      ringRadiusWorld: 0,
      fovDeg: 50,
      aspect: 0.48,
      orbitUp: 'z',
    })
    const camera = new THREE.PerspectiveCamera(50, 0.48)
    camera.up.set(0, 0, 1)
    new CameraController(pose, CAMERA_LIMITS).applyToCamera(camera)
    camera.updateMatrixWorld()
    const light = toStar.clone().transformDirection(camera.matrixWorldInverse)
    const north = pole.clone().transformDirection(camera.matrixWorldInverse)
    expect(THREE.MathUtils.radToDeg(camera.position.angleTo(toStar))).toBeCloseTo(40, 8)
    expect(light.x).toBeGreaterThan(0)
    expect(light.y).toBeCloseTo(0, 9)
    expect(THREE.MathUtils.radToDeg(Math.atan2(north.x, north.y))).toBeCloseTo(-21, 8)
  })

  test.each([0.43, 1, 1.52, 3.7])('fits the disk and projected rings at aspect %s', (aspect) => {
    const toStar = new THREE.Vector3(-3, -4, 0)
    for (const body of SOL_SCENE.bodies) {
      const phaseDeg = body.daylightPhaseDeg
      if (phaseDeg == null) continue
      for (const { planetMultiplier } of Object.values(SOL_SCENE.viewer.scalePresets)) {
        const { radiusKm, appearance } = body.style
        const radiusWorld = ((appearance.figure?.equatorialRadiusKm ?? radiusKm) * planetMultiplier) / KM_PER_UNIT
        const ringRadiusWorld = (radiusKm * planetMultiplier * (appearance.rings?.outerRadiusRatio ?? 0)) / KM_PER_UNIT
        for (const fovDeg of [30, 50, 90]) {
          for (const latitude of [-90, -82, -26, 0, 26, 82, 89.99999]) {
            const pole = new THREE.Vector3(0, 0, 1).applyAxisAngle(
              new THREE.Vector3(0.8, -0.6, 0),
              THREE.MathUtils.degToRad(latitude),
            )
            const pose = daylightFocusPose({
              toStar,
              pole,
              phaseDeg,
              radiusWorld,
              ringRadiusWorld,
              fovDeg,
              aspect,
              orbitUp: 'z',
            })
            const camera = new THREE.PerspectiveCamera(fovDeg, aspect, Math.min(0.01, pose.radius / 10), 10_000)
            camera.up.set(0, 0, 1)
            new CameraController(pose, CAMERA_LIMITS).applyToCamera(camera)
            camera.updateMatrixWorld()
            const center = new THREE.Vector3().project(camera)
            expect(Math.hypot(center.x, center.y)).toBeLessThan(1e-9)
            expect(THREE.MathUtils.radToDeg(camera.position.angleTo(toStar))).toBeCloseTo(phaseDeg, 7)
            const light = toStar.clone().transformDirection(camera.matrixWorldInverse)
            expect(light.x).toBeGreaterThan(0)
            expect(light.y).toBeCloseTo(0, 8)
            const disk =
              Math.tan(Math.asin(radiusWorld / camera.position.length())) /
              (Math.tan(THREE.MathUtils.degToRad(fovDeg / 2)) * Math.min(1, aspect))
            expect(disk).toBeLessThanOrEqual(0.760001)
            if (!ringRadiusWorld) {
              expect(disk).toBeCloseTo(0.76, 8)
              continue
            }
            // Independently project points around the actual equator through the camera.
            const rim = new THREE.Vector3(0.8, -0.6, 0).multiplyScalar(ringRadiusWorld)
            let extent = 0
            let depth = 0
            for (let i = 0; i < 720; i++) {
              const point = rim
                .clone()
                .applyAxisAngle(pole, (i * Math.PI) / 360)
                .project(camera)
              extent = Math.max(extent, Math.abs(point.x), Math.abs(point.y))
              depth = Math.max(depth, Math.abs(point.z))
            }
            expect(depth).toBeLessThan(1)
            expect(extent).toBeLessThanOrEqual(0.860001)
            if (aspect <= 1) expect(extent).toBeCloseTo(0.86, 3)
          }
        }
      }
    }
  })
})

describe('focusAutoZoom', () => {
  test('keeps a surface in frame at physical and enlarged scales on narrow screens', () => {
    for (const aspect of [0.48, 1.6]) {
      for (const radius of [0.007119, 0.225]) {
        const distance = surfaceViewDistance(radius, 50, aspect)
        const disk = Math.tan(Math.asin(radius / distance)) / Math.tan(THREE.MathUtils.degToRad(25))
        expect(disk / Math.min(1, aspect)).toBeCloseTo(0.8)
      }
    }
  })

  test('uses the current spin and rendered scale when centering a chosen meridian', () => {
    const camera = new THREE.PerspectiveCamera()
    camera.up.set(0, 0, 1)
    for (const spin of [0, 1.2, 3.1]) {
      const rotation = new THREE.Matrix4().makeRotationX(-Math.PI / 2).multiply(new THREE.Matrix4().makeRotationZ(spin))
      const longitude = -0.9
      const radius = 0.03 + spin
      const pose = bodyFixedFocusPose(rotation, longitude, radius)
      new CameraController(pose).applyToCamera(camera)
      const offset = new THREE.Vector3(Math.cos(longitude + spin), 0, -Math.sin(longitude + spin))
      expect(camera.position.distanceTo(offset.multiplyScalar(radius))).toBeLessThan(1e-8)
      expect(new THREE.Vector3(0, 1, 0).applyQuaternion(camera.quaternion).y).toBeCloseTo(1)
    }
  })

  test('does not auto-zoom in e2e mode', () => {
    expect(
      shouldAutoZoomOnFocusChange({
        isE2e: true,
        nextFocusBody: 'SUN',
        lastAutoZoomFocusBody: 'EARTH',
        skipAutoZoomForFocusBody: null,
      }),
    ).toBe(false)
  })

  test('does not auto-zoom when focus body did not change', () => {
    expect(
      shouldAutoZoomOnFocusChange({
        isE2e: false,
        nextFocusBody: 'SUN',
        lastAutoZoomFocusBody: 'SUN',
        skipAutoZoomForFocusBody: null,
      }),
    ).toBe(false)
  })

  test('does not auto-zoom when a skip token matches the next focus body', () => {
    expect(
      shouldAutoZoomOnFocusChange({
        isE2e: false,
        nextFocusBody: 'SUN',
        lastAutoZoomFocusBody: 'EARTH',
        skipAutoZoomForFocusBody: 'SUN',
      }),
    ).toBe(false)
  })

  test('auto-zooms when focus body changes and no skip token is present', () => {
    expect(
      shouldAutoZoomOnFocusChange({
        isE2e: false,
        nextFocusBody: 'SUN',
        lastAutoZoomFocusBody: 'EARTH',
        skipAutoZoomForFocusBody: null,
      }),
    ).toBe(true)
  })
})
