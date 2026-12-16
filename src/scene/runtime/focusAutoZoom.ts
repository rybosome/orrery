import * as THREE from 'three'

import { CameraController, type OrbitUp } from '../../controls/CameraController.js'
import type { BodyRef } from '../../spice/types.js'

/** Fit the apparent disk to 80% of the shorter viewport dimension, including portrait. */
export function surfaceViewDistance(radiusWorld: number, fovDeg: number, aspect: number) {
  const halfAngle = Math.atan(0.8 * Math.min(1, aspect) * Math.tan(THREE.MathUtils.degToRad(fovDeg) / 2))
  return radiusWorld / Math.sin(halfAngle)
}

/** Look at the equator from the chosen body longitude, with body north at the top. */
export function bodyFixedFocusPose(rotation: THREE.Matrix4, longitude: number, radius: number, orbitUp: OrbitUp = 'z') {
  const position = new THREE.Vector3(Math.cos(longitude), Math.sin(longitude), 0)
    .applyMatrix4(rotation)
    .multiplyScalar(radius)
  const north = new THREE.Vector3(0, 0, 1).transformDirection(rotation)
  const view = new THREE.Matrix4().lookAt(position, new THREE.Vector3(), north)
  return CameraController.stateFromPose(
    { position, quaternion: new THREE.Quaternion().setFromRotationMatrix(view) },
    orbitUp,
  )
}

/**
 * Determines whether `updateScene` should run its focus-change auto-zoom logic.
 *
 * Some UI flows (e.g. scale presets) intentionally set a specific camera radius
 * while also changing `focusBody`. In those cases we want to skip the runtime's
 * body-size-based auto-zoom for exactly one focus change.
 */
export function shouldAutoZoomOnFocusChange(args: {
  isE2e: boolean
  nextFocusBody: BodyRef
  lastAutoZoomFocusBody: BodyRef | undefined
  skipAutoZoomForFocusBody: BodyRef | null
}): boolean {
  const { isE2e, nextFocusBody, lastAutoZoomFocusBody, skipAutoZoomForFocusBody } = args

  if (isE2e) return false
  if (String(nextFocusBody) === String(lastAutoZoomFocusBody)) return false
  if (skipAutoZoomForFocusBody != null && String(skipAutoZoomForFocusBody) === String(nextFocusBody)) return false
  return true
}
