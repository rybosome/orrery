import * as THREE from 'three'

import { CameraController, type OrbitUp } from '../../controls/CameraController.js'
import type { BodyRef } from '../../spice/types.js'

/** Fit the apparent disk to a fraction of the shorter viewport dimension, including portrait. */
export function surfaceViewDistance(radiusWorld: number, fovDeg: number, aspect: number, fraction = 0.8) {
  const halfAngle = Math.atan(fraction * Math.min(1, aspect) * Math.tan(THREE.MathUtils.degToRad(fovDeg) / 2))
  return radiusWorld / Math.sin(halfAngle)
}

/** Light from screen right, preserving the body's pole, rotation and current scale. */
export function daylightFocusPose(options: {
  toStar: THREE.Vector3
  pole: THREE.Vector3
  phaseDeg: number
  northDeg?: number
  radiusWorld: number
  ringRadiusWorld: number
  fovDeg: number
  aspect: number
  orbitUp: OrbitUp
}) {
  const { toStar, pole, phaseDeg, radiusWorld, ringRadiusWorld, fovDeg, aspect, orbitUp } = options
  const sun = toStar.clone().normalize()
  const up = pole.clone().projectOnPlane(sun)
  const phase = THREE.MathUtils.degToRad(phaseDeg)
  // At a solar pole the projected spin axis gives no reliable roll reference.
  if (up.lengthSq() < 1e-8) {
    if (Math.abs(sun.z) < 0.9) up.set(0, 0, 1)
    else up.set(0, 1, 0)
    up.projectOnPlane(sun)
  } else if (options.northDeg != null) {
    // Rotate the observer around the Sun direction to leave the light horizontal.
    // In this basis the projected pole has x = cos(phase) sin(turn) + k,
    // y = cos(turn), in units of the pole's projection perpendicular to the Sun.
    const k = (pole.dot(sun) * Math.sin(phase)) / up.length()
    const slope = Math.tan(THREE.MathUtils.degToRad(options.northDeg))
    const c = Math.cos(phase)
    const offset = k / Math.hypot(c, slope)
    // The requested tilt can be unreachable close to a solar pole.
    if (Math.abs(offset) <= 1) up.applyAxisAngle(sun, Math.atan2(slope, c) - Math.asin(offset))
  }
  up.normalize()
  const back = sun.applyAxisAngle(up, -phase)
  const right = up.clone().cross(back).normalize()
  let distance = surfaceViewDistance(radiusWorld, fovDeg, aspect, 0.76)

  if (ringRadiusWorld > 0) {
    // A rim point p fits one side when d >= p · (back ± axis / halfSpan).
    // Maximize on the actual circle by projecting the vector into its plane.
    const halfHeight = 0.86 * Math.tan(THREE.MathUtils.degToRad(fovDeg) / 2)
    const fit = (axis: THREE.Vector3, halfSpan: number) => {
      for (const sign of [-1, 1]) {
        const bound = back
          .clone()
          .addScaledVector(axis, sign / halfSpan)
          .projectOnPlane(pole)
        distance = Math.max(distance, ringRadiusWorld * bound.length())
      }
    }
    fit(right, aspect * halfHeight)
    fit(up, halfHeight)
    // On ultra-wide views the near side of an edge-on ring can reach the near plane.
    distance = Math.max(distance, (ringRadiusWorld * back.clone().projectOnPlane(pole).length()) / 0.89)
  }

  const view = new THREE.Matrix4().makeBasis(right, up, back)
  return CameraController.stateFromPose(
    { position: back.multiplyScalar(distance), quaternion: new THREE.Quaternion().setFromRotationMatrix(view) },
    orbitUp,
  )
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
