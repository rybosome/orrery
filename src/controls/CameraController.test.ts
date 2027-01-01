import * as THREE from 'three'
import { expect, test } from 'vitest'

import { bodyFixedFocusPose } from '../scene/runtime/focusAutoZoom.js'
import { KEPLER47_SCENE } from '../scenes/kepler47.js'
import { TRAPPIST1_SCENE } from '../scenes/trappist1.js'
import { SOL_SCENE } from '../scenes/sol.js'
import { CameraController } from './CameraController.js'
import { computeOrbitAnglesToKeepPointInView } from './sunFocus.js'

test('Sol retains its Z-up orbit, including the direction of yaw and pitch', () => {
  const camera = new THREE.PerspectiveCamera()
  camera.up.set(0, 0, 1)
  const controller = new CameraController(SOL_SCENE.viewer.homePoses.get('EARTH')!)
  controller.resetLookOffset(SOL_SCENE.viewer.orbitalNorth)
  controller.yaw = Math.PI / 2
  controller.pitch = Math.PI / 6
  controller.applyToCamera(camera)
  const offset = camera.position.clone().sub(controller.target).normalize()
  expect(offset.distanceTo(new THREE.Vector3(0, Math.sqrt(3) / 2, 0.5))).toBeLessThan(1e-10)
  expect(camera.up.toArray()).toEqual([0, 0, 1])
})

test('orbiting b crosses the old Z pole without roll or a pitch reversal', () => {
  const camera = new THREE.PerspectiveCamera()
  const rotation = new THREE.Matrix4().makeRotationX(-Math.PI / 2)
  const pose = bodyFixedFocusPose(rotation, -0.9, 1, 'y')
  const controller = new CameraController(pose, { orbitUp: 'y' })
  expect(controller.lookRoll).toBeCloseTo(0)
  for (const yaw of [0, Math.PI / 2, Math.PI, (3 * Math.PI) / 2]) {
    controller.yaw = yaw
    controller.applyToCamera(camera)
    expect(camera.position.distanceTo(new THREE.Vector3(Math.cos(yaw), 0, -Math.sin(yaw)))).toBeLessThan(1e-10)
    expect(new THREE.Vector3(0, 1, 0).applyQuaternion(camera.quaternion).y).toBeCloseTo(1)
  }
  controller.pitch += Math.PI / 6
  controller.applyToCamera(camera)
  expect(camera.position.y).toBeCloseTo(0.5)

  const star = new THREE.Vector3(1, 0, -1)
  const angles = computeOrbitAnglesToKeepPointInView({
    pointWorld: controller.toOrbitFrame(star),
    cameraFovDeg: 50,
    cameraAspect: 1,
  })
  controller.restore({ ...pose, ...angles })
  controller.applyToCamera(camera)
  expect(camera.getWorldDirection(new THREE.Vector3()).angleTo(star)).toBeCloseTo(THREE.MathUtils.degToRad(14))
})

test('legacy Z-up shares preserve their world pose in the Y-up controller', () => {
  const state = {
    target: new THREE.Vector3(1, 2, 3),
    radius: 26,
    yaw: 0.55,
    pitch: 0.18,
    lookYaw: 0.1,
    lookPitch: 0.2,
    lookRoll: 0.3,
  }
  const original = new THREE.PerspectiveCamera()
  original.up.set(0, 0, 1)
  new CameraController(state).applyToCamera(original)
  const controller = new CameraController(state, { orbitUp: 'y' })
  controller.restoreSharedView(state)
  const restored = new THREE.PerspectiveCamera()
  controller.applyToCamera(restored)
  expect(restored.position.distanceTo(original.position)).toBeLessThan(1e-10)
  expect(restored.quaternion.angleTo(original.quaternion)).toBeLessThan(1e-7)
})

test.each([0, Math.PI / 2, -Math.PI / 2, Math.PI])(
  'gestures follow the screen at roll %f in both orbit frames',
  (roll) => {
    for (const up of ['y', 'z'] as const) {
      const camera = new THREE.PerspectiveCamera(50, 1, 0.001, 100)
      camera.up.set(0, 0, 1)
      const state = {
        target: new THREE.Vector3(),
        radius: 5,
        yaw: 0,
        pitch: 0,
        lookYaw: 0,
        lookPitch: 0,
        lookRoll: roll,
      }
      const controller = new CameraController(state, { orbitUp: up })
      controller.applyToCamera(camera)
      const inverse = camera.quaternion.clone().invert()
      const start = camera.position.clone()
      controller.pan(80, 30, camera, { width: 1000, height: 1000 })
      controller.applyToCamera(camera)
      camera.updateMatrixWorld()
      const point = new THREE.Vector3().project(camera)
      expect(point.x * 500).toBeCloseTo(80, 6)
      expect(point.y * 500).toBeCloseTo(-30, 6)
      controller.restore(state)
      controller.orbit(0.01, 0.02)
      controller.applyToCamera(camera)
      const delta = camera.position.clone().sub(start).applyQuaternion(inverse)
      expect(delta.x).toBeCloseTo(0.05, 4)
      expect(delta.y).toBeCloseTo(0.1, 4)
      controller.restore(state)
      controller.applyFreeLookDelta(10, 20, 0.001)
      controller.applyToCamera(camera)
      const dir = camera.getWorldDirection(new THREE.Vector3()).applyQuaternion(inverse)
      expect(dir.x).toBeCloseTo(-0.01, 4)
      expect(dir.y).toBeCloseTo(-0.02, 4)
    }
  },
)

test.each([SOL_SCENE, TRAPPIST1_SCENE, KEPLER47_SCENE])(
  '$id recenters with upward drags moving north and leftward drags east',
  ({ viewer }) => {
    const orbitUp = 'orbitUp' in viewer ? viewer.orbitUp : 'z'
    const north = viewer.orbitalNorth
    const camera = new THREE.PerspectiveCamera()
    if (orbitUp === 'z') camera.up.set(0, 0, 1)
    const initial = {
      target: new THREE.Vector3(),
      radius: 1,
      yaw: 0,
      pitch: 0,
      lookYaw: 0.2,
      lookPitch: -0.3,
      lookRoll: 0.8,
    }
    const controller = new CameraController(initial, { orbitUp })
    controller.resetLookOffset(north)
    controller.applyToCamera(camera)
    expect(camera.getWorldDirection(new THREE.Vector3()).dot(camera.position)).toBeCloseTo(-1)
    const east = north.clone().cross(camera.position).normalize()
    const center = controller.snapshot()
    for (const sign of [-1, 1]) {
      controller.restore(center)
      controller.orbit(0, sign * 0.48)
      controller.applyToCamera(camera)
      expect(camera.position.dot(north) * sign).toBeGreaterThan(0.4)
      controller.restore(center)
      controller.orbit(sign * 0.48, 0)
      controller.applyToCamera(camera)
      expect(camera.position.dot(east) * sign).toBeGreaterThan(0.4)
    }
  },
)
