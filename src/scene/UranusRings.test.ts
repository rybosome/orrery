import * as THREE from 'three'
import { expect, it, vi } from 'vitest'
import { RADIANCE_LAYER } from '../renderLayers.js'
import { createUranusRings, uranusPeriapse } from './UranusRings.js'

// Independent CSPICE pxform J2000 → IAU_URANUS, naif0012 and pck00011.
// Epsilon's positive pole is antiparallel to weather north.
it.each([
  [-1577879958.8160586, -0.9977426419408704, -0.06715370766273701],
  [-440208000, -0.1467925981531368, 0.9891672927909878],
  [0, 0.23033765861421143, -0.9731107660611523],
  [315576066.2, -0.6205891303586432, -0.7841359137807061],
  [721350669.2, 0.6446723664104629, -0.764458985156649],
  [1577966349.1839423, -0.9538454393581475, 0.30029798170427774],
])('projects the inertial apsis at ET %s', (et, x, y) => {
  const out = new THREE.Vector2()
  expect(uranusPeriapse(et, out)).toBe(out)
  expect(out.distanceTo(new THREE.Vector2(x, y))).toBeLessThan(1e-9)
})

it('keeps the sheet relightable with the globe outside the view, including absolute time jumps', () => {
  const globe = new THREE.Mesh(new THREE.SphereGeometry(), new THREE.MeshStandardMaterial())
  const rings = createUranusRings(globe, true, new THREE.Uniform(1))
  const sheet = globe.children[0] as THREE.Mesh<THREE.RingGeometry, THREE.ShaderMaterial>
  const u = rings.uniforms
  expect(sheet.layers.isEnabled(RADIANCE_LAYER)).toBe(true)
  expect(sheet.material.premultipliedAlpha).toBe(true)
  expect(sheet.material.depthWrite).toBe(false)
  expect(sheet.geometry.parameters.outerRadius * 25362).toBeGreaterThan(51603.83)
  expect(sheet.geometry.parameters.innerRadius * 25362).toBeLessThan(41837)
  const release = [vi.spyOn(sheet.geometry, 'dispose'), vi.spyOn(sheet.material, 'dispose')]
  const camera = new THREE.PerspectiveCamera(35, 1, 0.01, 1000)
  const renderer = { getDrawingBufferSize: (v: THREE.Vector2) => v.set(1440, 960) } as THREE.WebGLRenderer
  const draw = () =>
    sheet.onBeforeRender(renderer, new THREE.Scene(), camera, sheet.geometry, sheet.material, new THREE.Group())
  globe.position.set(1, 2, 3)
  globe.rotation.z = Math.PI / 2
  const light = new THREE.Vector3(0, 1, 0)
  for (const scale of [0.001, 1, 800]) {
    globe.scale.setScalar(scale)
    globe.updateMatrixWorld()
    camera.position.copy(globe.position).add(new THREE.Vector3(0, 6, 1).multiplyScalar(scale))
    camera.updateMatrixWorld()
    for (const et of [0, 721350669.2, 721350669.2, -440208000, 0]) {
      rings.update(light, et, 3e9)
      draw()
      expect(u.uObserver.value.distanceTo(new THREE.Vector3(6, 0, 1).multiplyScalar(25362))).toBeLessThan(1e-6)
      expect(u.uLight.value.distanceTo(new THREE.Vector3(1, 0, 0))).toBeLessThan(1e-10)
      expect(u.uSolar.value).toBeCloseTo(695700 / 3e9, 12)
      expect(u.uApse.value.equals(uranusPeriapse(et))).toBe(true)
      expect(u.uSupport.value.z).toEqual(1)
    }
    camera.position.z = globe.position.z
    camera.updateMatrixWorld()
    draw()
    expect(u.uSupport.value.z).toBeCloseTo(0, 8)
  }
  for (const [layer, disk, plane, cast] of [
    ['clear', true, false, false],
    ['ringShadow', true, false, true],
    ['rings', false, true, false],
    ['all', true, true, true],
  ] as const) {
    rings.display(layer)
    expect([globe.material.visible, sheet.visible, u.uShadows.value]).toEqual([disk, plane, cast])
  }
  rings.dispose()
  expect(globe.children).toHaveLength(0)
  for (const spy of release) expect(spy).toHaveBeenCalledOnce()
  globe.geometry.dispose()
  globe.material.dispose()
})
