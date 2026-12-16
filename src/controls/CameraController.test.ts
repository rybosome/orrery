import * as THREE from 'three'
import { expect, test } from 'vitest'

import { bodyFixedFocusPose } from '../scene/runtime/focusAutoZoom.js'
import { SOL_SCENE } from '../scenes/sol.js'
import { CameraController } from './CameraController.js'
import { computeOrbitAnglesToKeepPointInView } from './sunFocus.js'

test('Sol retains its Z-up orbit, including the direction of yaw and pitch', () => {
  const camera = new THREE.PerspectiveCamera()
  camera.up.set(0, 0, 1)
  const controller = new CameraController(SOL_SCENE.viewer.homePoses.get('EARTH')!)
  controller.resetLookOffset()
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
