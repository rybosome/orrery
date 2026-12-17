import { MathUtils, Vector3, type Object3D, type PerspectiveCamera } from 'three'

export type Point = { x: number; y: number }
export type System = Point & {
  kind: 'system'
  scene: 'sol' | 'trappist-1'
  name: string
  title: string
  description: string
  arrival: string
  direction: Vector3
}
export type Reference = Point & {
  kind: 'star' | 'cluster'
  name: string
  distance: number
  weight: number
  named: boolean
}
export type Target = System | Reference

// TRAPPIST-1 in the Sun's J2000 frame (NASA Exoplanet Archive).
const ra = MathUtils.degToRad(346.6264)
const dec = MathUtils.degToRad(-5.04345)
const toTrappist = new Vector3(Math.cos(dec) * Math.cos(ra), Math.cos(dec) * Math.sin(ra), Math.sin(dec))
export const separation = 40.5

export const sun: System = {
  kind: 'system',
  scene: 'sol',
  name: 'Sol',
  title: 'Sol (our system)',
  description: 'Eight planets orbit the Sun, from Mercury to Neptune.',
  arrival: 'Earth',
  x: 0,
  y: 0,
  // The TRAPPIST1_AGOL kernel frame has +Z toward the observer.
  direction: new Vector3(0, 0, 1),
}
export const trappist: System = {
  kind: 'system',
  scene: 'trappist-1',
  name: 'TRAPPIST-1',
  title: 'TRAPPIST-1',
  description: 'Seven rocky planets orbit this ultracool red dwarf.',
  arrival: 'TRAPPIST-1 b',
  // The atlas looks down from Galactic north, with the Galactic center up.
  x: -separation * toTrappist.dot(new Vector3(0.49410943, -0.44482963, 0.74698224)),
  y: -separation * toTrappist.dot(new Vector3(-0.05487556, -0.87343709, -0.483835)),
  direction: toTrappist,
}
export const systems = [sun, trappist]
export const projectedSeparation = Math.hypot(trappist.x - sun.x, trappist.y - sun.y)

/** Project a direction at infinity, without camera translation or far-plane clipping. */
export function projectDestination(
  system: System,
  camera: PerspectiveCamera,
  bodies: readonly Object3D[],
): Point | null {
  const dir = system.direction
  const v = dir.clone().transformDirection(camera.matrixWorldInverse)
  if (v.z >= 0) return null
  v.applyMatrix4(camera.projectionMatrix)
  if (Math.abs(v.x) > 1 || Math.abs(v.y) > 1) return null
  // The pickable unit spheres already have their displayed radius and floating origin.
  const offset = new Vector3()
  for (const body of bodies) {
    if (!body.visible) continue
    offset.subVectors(body.position, camera.position)
    const along = offset.dot(dir)
    if (along > 0 && offset.addScaledVector(dir, -along).lengthSq() < body.scale.x ** 2) return null
  }
  return { x: (v.x + 1) / 2, y: (1 - v.y) / 2 }
}
