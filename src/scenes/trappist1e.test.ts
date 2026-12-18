import * as THREE from 'three'
import { expect, it } from 'vitest'
import { createBodyMesh } from '../scene/BodyMesh.js'
import { getSceneDefinition } from './sceneCatalog.js'

const system = getSceneDefinition('trappist-1')!
const planet = system.bodies.find((b) => b.id === 'e')!
it('centers The Breakwater in the fixed frame without moving its weather', () => {
  expect(planet.bodyFixedFrame).toBe('TRAPPIST1_E_FIXED')
  expect(planet.style.radiusKm).toBe(5868)
  expect(THREE.MathUtils.radToDeg(planet.focusLongitudeRad!)).toBeCloseTo(0.483092 - 52, 6)
  const appearance = planet.style.appearance
  expect(appearance.textureLongitudeOffsetRad).toBeUndefined()
  expect(appearance.clouds).toBeUndefined()
  expect(appearance.water).toBeUndefined()
  expect(appearance.wet).toMatchObject({
    prefix: 'static/textures/planets/trappist-1e-',
    radiusKm: planet.style.radiusKm,
    sunDiameterDeg: 2.15912,
    color: system.primaryLight!.color,
    intensity: system.primaryLight!.intensity,
    tint: [1, 1.54, 2.32],
  })
  expect(system.bodies.filter((b) => b.style.appearance.wet)).toEqual([planet])
  expect(planet.research?.artworkLabel).toBe('Imagined surface')
  expect(planet.research?.interpretation).toContain('The Breakwater')
})

it('uses one depth surface and tracks illumination with time paused', async () => {
  let resume!: () => void
  const body = createBodyMesh({
    appearance: planet.style.appearance,
    deferTexturesUntil: new Promise<void>((resolve) => {
      resume = resolve
    }),
  })
  const shader = { uniforms: {} } as Parameters<typeof body.mesh.material.onBeforeCompile>[0]
  body.mesh.material.onBeforeCompile(shader, {} as THREE.WebGLRenderer)
  expect(body.mesh.children).toHaveLength(0)
  for (const side of [1, -1]) {
    body.update!({ sunDirWorld: new THREE.Vector3(side, 0, 0), etSec: 0, sunLightIntensity: 1.05 })
    expect(shader.uniforms.uSunDirWorld.value.x).toBe(side)
    expect(shader.uniforms.wetEnergy.value).toBe(0.5)
  }
  expect(shader.uniforms.wetStarRadius.value).toBeCloseTo(THREE.MathUtils.degToRad(2.15912 / 2), 8)
  body.setWetDisplay!(11, true, true)
  expect(shader.uniforms.wetMode.value).toBe(11)
  expect(shader.uniforms.wetTint.value.toArray()).toEqual([1, 1, 1])
  body.setWetDisplay!(0, false, false)
  expect(shader.uniforms.wetRaw.value).toBe(false)
  expect(shader.uniforms.wetTint.value.toArray()).toEqual([1, 1.54, 2.32])
  body.dispose()
  resume()
  await body.ready
  expect(shader.uniforms.wetLevel.value).toBe(0)
})
