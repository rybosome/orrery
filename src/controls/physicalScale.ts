import * as THREE from 'three'

import { CameraController, type CameraControllerState, type OrbitUp } from './CameraController.js'

export const KM_PER_UNIT = 1_000_000
export const LIGHT_KM_S = 299_792.458
// Leave enough room to fit Neptune even on tall phones.
export const CAMERA_LIMITS = { minRadius: 0.002, maxRadius: 50_000 }

/** Span of a perpendicular plane at the given depth along the shorter canvas dimension. */
export function viewSpan(radius: number, fovDeg: number, aspect: number) {
  return 2 * radius * Math.tan(THREE.MathUtils.degToRad(fovDeg / 2)) * Math.min(1, aspect)
}

/** A planet and its star at true size, with the planet still covering the orbit pivot on screen. */
export function faceStarPose(
  toStar: THREE.Vector3,
  planetRadius: number,
  north: THREE.Vector3,
  fovDeg: number,
  aspect: number,
  orbitUp: OrbitUp,
  home?: CameraControllerState,
) {
  const portrait = aspect < 1
  const halfHeight = Math.tan(THREE.MathUtils.degToRad(fovDeg / 2))
  // Use the same 30,000 km field for terrestrial arrivals. Back up for larger planets.
  const span = Math.max(30_000 / KM_PER_UNIT, planetRadius * 4)
  const depth = span / viewSpan(1, fovDeg, aspect)
  if (home && !portrait) {
    // Keep the complete authored aim. Only the distance changes to match the shared field.
    const radius = depth / (Math.cos(home.lookYaw) * Math.cos(home.lookPitch))
    const preferred = { ...home, radius }
    const camera = new THREE.PerspectiveCamera(fovDeg, aspect)
    if (orbitUp === 'z') camera.up.set(0, 0, 1)
    new CameraController(preferred, { orbitUp }).applyToCamera(camera)
    const star = toStar.clone().applyQuaternion(camera.quaternion.clone().invert())
    const halfField = -star.z * halfHeight
    // Leave clearance around Earth's limb and the top and bottom of the frame.
    if (star.z < 0 && star.x < -0.55 * halfField && Math.abs(star.y) < 0.8 * halfField) {
      // On narrower screens orbit just enough to bring the Sun inside the left
      // edge. Rotate the position and aim together so Earth stays centered.
      const turn = Math.atan2(-star.x, -star.z) - Math.atan(0.92 * aspect * halfHeight)
      if (turn <= 0) return preferred
      const axis = new THREE.Vector3(0, 1, 0).applyQuaternion(camera.quaternion)
      camera.position.sub(home.target).applyAxisAngle(axis, turn).add(home.target)
      camera.rotateY(turn)
      return CameraController.stateFromPose(
        { position: camera.position, quaternion: camera.quaternion, target: home.target },
        orbitUp,
      )
    }
  }
  // Keep Earth centered in the adaptive view too. For other planets, offset
  // parallel to the image plane, reserving room for the near limb with wide lenses.
  const shift = home ? 0 : Math.atan2(planetRadius * (fovDeg > 70 ? 0.48 : 0.72), depth)
  const radius = depth / Math.cos(shift)
  const starAngle = Math.atan(0.74 * halfHeight * (portrait ? 1 : Math.min(aspect, 1.8)))
  // In portrait, put the star above the planet. In landscape, put it to the left.
  const outward = toStar.clone().normalize().negate()
  const up = north.clone().projectOnPlane(outward).normalize()
  const axis = portrait ? outward.clone().cross(up).normalize() : up.clone().negate()
  const position = outward
    .clone()
    .applyAxisAngle(axis, starAngle + shift)
    .multiplyScalar(radius)
  const view = outward.clone().applyAxisAngle(axis, starAngle)
  const rotation = new THREE.Matrix4().lookAt(view, new THREE.Vector3(), up)
  return CameraController.stateFromPose(
    { position, quaternion: new THREE.Quaternion().setFromRotationMatrix(rotation) },
    orbitUp,
  )
}

const number = new Intl.NumberFormat('en-US', { maximumSignificantDigits: 3 })

/** Compact kilometer distances for the zoom control and scale bar. */
export function formatKm(km: number) {
  if (km >= 1e9) return number.format(km / 1e9) + ' B km'
  if (km >= 1e6) return number.format(km / 1e6) + ' M km'
  return number.format(km) + ' km'
}

/** Light travel time with units chosen for the current range. */
export function lightTime(seconds: number) {
  if (seconds < 1) return number.format(seconds * 1000) + ' light-ms'
  if (seconds < 60) return number.format(seconds) + ' light-s'
  if (seconds < 3600) return number.format(seconds / 60) + ' light-min'
  return number.format(seconds / 3600) + ' light-h'
}
