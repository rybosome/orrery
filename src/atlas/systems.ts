import { MathUtils, Matrix4, Vector3, type Object3D, type PerspectiveCamera } from 'three'

export type Point = { x: number; y: number }
export type System = Point & {
  kind: 'system'
  scene: 'sol' | 'trappist-1' | 'kepler-47'
  name: string
  title: string
  description: string
  arrival: string
  planets: number
  position: Vector3
  toLocal: Matrix4
}
export type Reference = Point & {
  kind: 'star' | 'cluster'
  name: string
  distance: number
  weight: number
  named: boolean
}
export type Target = System | Reference

// J2000 right ascension and declination in degrees. Catalogue sources
// and the otherwise unconstrained roll of each transit fit are in docs/star-atlas.md.
function equatorial(ra: number, dec: number) {
  const a = MathUtils.degToRad(ra),
    d = MathUtils.degToRad(dec)
  return new Vector3(Math.cos(d) * Math.cos(a), Math.cos(d) * Math.sin(a), Math.sin(d))
}
const pole = equatorial(192.85948, 27.12825)
const galacticX = new Vector3(-0.05487556, -0.87343709, -0.483835)
const galacticY = new Vector3(0.49410943, -0.44482963, 0.74698224)

function location(ra: number, dec: number, lightYears: number, roll: number) {
  const position = equatorial(ra, dec).multiplyScalar(lightYears)
  // Both transit fits have local +Z toward Sol. Align projected Galactic
  // north with the sky artwork, measuring roll from local +Y toward +X.
  const back = position.clone().normalize().negate()
  const up = pole.clone().projectOnPlane(back).normalize()
  const right = up.clone().cross(back)
  const toLocal = new Matrix4()
    .makeRotationZ(-MathUtils.degToRad(roll))
    .multiply(new Matrix4().makeBasis(right, up, back).transpose())
  return { position, toLocal, x: -position.dot(galacticY), y: -position.dot(galacticX) }
}

export const sun: System = {
  kind: 'system',
  scene: 'sol',
  name: 'Sol',
  title: 'Sol (our system)',
  planets: 8,
  description: 'Eight planets orbit the Sun, from Mercury to Neptune.',
  arrival: 'Earth',
  x: 0,
  y: 0,
  position: new Vector3(),
  toLocal: new Matrix4(),
}
export const trappist: System = {
  kind: 'system',
  scene: 'trappist-1',
  name: 'TRAPPIST-1',
  title: 'TRAPPIST-1',
  planets: 7,
  description: 'Seven rocky planets orbit this ultracool red dwarf.',
  arrival: 'TRAPPIST-1 b',
  ...location(346.6264, -5.04345, 40.5, 40),
}
export const kepler: System = {
  kind: 'system',
  scene: 'kepler-47',
  name: 'Kepler-47',
  title: 'Kepler-47',
  planets: 3,
  description: 'Three planets orbit a pair of eclipsing stars.',
  arrival: 'Kepler-47 b',
  ...location(295.2978883, 46.9204303, 1025.02 * 3.26156378, -56),
}
export const systems = [sun, trappist, kepler]
/** Orient each transit model's sky using the same rotation as the travel markers. */
export const galacticNorth = (home: System) => pole.clone().transformDirection(home.toLocal)

/** Two distinct distance measures and the sight line in the departure frame. */
export function route(home: System, target: System) {
  const delta = target.position.clone().sub(home.position)
  const projected = Math.hypot(target.x - home.x, target.y - home.y)
  const distance = delta.length()
  return {
    direction: delta.transformDirection(home.toLocal),
    projected,
    distance,
    label: distance.toLocaleString('en-US', { maximumFractionDigits: distance > 1000 ? 0 : 1 }),
  }
}

/** Project a direction at infinity, without camera translation or far-plane clipping. */
export function projectDestination(dir: Vector3, camera: PerspectiveCamera, bodies: readonly Object3D[]): Point | null {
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
