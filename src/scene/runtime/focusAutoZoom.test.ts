import * as THREE from 'three'
import { describe, expect, test } from 'vitest'

import { CameraController } from '../../controls/CameraController.js'
import { bodyFixedFocusPose, shouldAutoZoomOnFocusChange, surfaceViewDistance } from './focusAutoZoom.js'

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
