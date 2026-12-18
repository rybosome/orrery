import { readFileSync } from 'node:fs'

import * as THREE from 'three'
import { expect, it } from 'vitest'

import { SOL_SCENE } from '../scenes/sol.js'
import { validateSceneDefinition } from '../scenes/sceneDefinition.js'
import { createBodyGeometry } from './bodyFigure.js'

const kernel = readFileSync('public/static/kernels/naif/pck/pck00011.tpc', 'utf8')
const giants = SOL_SCENE.bodies.filter((b) => b.style.appearance.figure)

it('uses the four kernel figures while preserving the mean radii', () => {
  expect(giants.map((b) => b.style.radiusKm)).toEqual([69911, 58232, 25362, 24622])
  for (const b of giants) {
    const { equatorialRadiusKm: a, polarRadiusKm: c, meanRadiusKm: r } = b.style.appearance.figure!
    const line = kernel.split('\n').find((s) => s.includes(`BODY${b.naifIds!.body}_RADII`))!
    expect(line.split('(')[1].split(')')[0].trim().split(/\s+/).map(Number)).toEqual([a, a, c])
    expect(r).toBe(b.style.radiusKm)
  }
})

it('rejects mismatched mean radius and non-oblate figures', () => {
  for (const figure of [
    { meanRadiusKm: 10, equatorialRadiusKm: 11, polarRadiusKm: 8 },
    { meanRadiusKm: 69911, equatorialRadiusKm: 69911, polarRadiusKm: 70500 },
  ]) {
    expect(() =>
      validateSceneDefinition({
        ...SOL_SCENE,
        bodies: SOL_SCENE.bodies.map((b) =>
          b === giants[0] ? { ...b, style: { ...b.style, appearance: { ...b.style.appearance, figure } } } : b,
        ),
      }),
    ).toThrow('Invalid oblate')
  }
})

it.each(giants)('places the $id limb, normal, latitude and picks in the rotating body frame', (body) => {
  const { appearance, radiusKm: r } = body.style
  const { equatorialRadiusKm: a, polarRadiusKm: c } = appearance.figure!
  const geo = createBodyGeometry(appearance)
  expect(geo.boundingSphere!.radius).toBeCloseTo(a / r, 6)
  expect(geo.boundingBox!.max.z).toBeCloseTo(c / r, 6)
  const { uv, position, normal } = geo.attributes
  const j =
    Math.round(geo.parameters.heightSegments / 4) * (geo.parameters.widthSegments + 1) +
    geo.parameters.widthSegments / 2
  const p = new THREE.Vector3().fromBufferAttribute(position, j)
  const n = new THREE.Vector3().fromBufferAttribute(normal, j)
  expect(p.x).toBeCloseTo(a / r / Math.sqrt(2), 6)
  expect(p.y).toBeCloseTo(0)
  expect(p.z).toBeCloseTo(c / r / Math.sqrt(2), 6)
  expect(n.z / n.x).toBeCloseTo(a / c, 6)
  expect(uv.getY(j)).toBeCloseTo(0.5 + Math.atan2(a, c) / Math.PI, 6)
  expect(uv.getX(j)).toBeCloseTo(0.5)
  const mesh = new THREE.Mesh(geo, new THREE.MeshBasicMaterial())
  mesh.rotation.set(0.24, 0.54, -1.11)
  for (const multiplier of [1, 800]) {
    mesh.scale.setScalar((r * multiplier) / 1e6)
    mesh.updateMatrixWorld()
    const pick = (x: number, z: number) => {
      const start = new THREE.Vector3(x / r, -4, z / r).applyMatrix4(mesh.matrixWorld)
      const toward = new THREE.Vector3(0, 1, 0).transformDirection(mesh.matrixWorld)
      return new THREE.Raycaster(start, toward).intersectObject(mesh, false).length
    }
    expect(pick(0.999 * a, 0)).toBeGreaterThan(0)
    expect(pick(1.001 * a, 0)).toBe(0)
    expect(pick(0, 0.999 * c)).toBeGreaterThan(0)
    expect(pick(0, 1.001 * c)).toBe(0)
  }
  mesh.material.dispose()
  geo.dispose()
})
