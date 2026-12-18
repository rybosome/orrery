import * as THREE from 'three'
import { describe, expect, it } from 'vitest'
import { createBodyMesh } from './BodyMesh.js'
import { giantPhaseGain } from './GiantClouds.js'

describe('cloud-deck photometry', () => {
  it('anchors visible color at 40 degrees and bounds the unobserved crescent', () => {
    const sample = (angle: number) => giantPhaseGain(Math.cos(THREE.MathUtils.degToRad(angle)), new THREE.Vector3())
    for (const c of sample(40).toArray()) expect(c).toBeCloseTo(0.855, 8)
    expect(sample(140).y).toBeCloseTo(2.07, 2)
    expect(sample(120).y).toBeGreaterThan(1.05)
    expect(sample(180).distanceTo(sample(140))).toBeLessThan(1e-6)
    for (let a = 0; a <= 180; ++a)
      for (const c of sample(a).toArray()) {
        expect(c).toBeGreaterThan(0.74)
        expect(c).toBeLessThan(2.1)
      }
  })

  it('updates illumination from the camera and Sun while simulation time is paused', async () => {
    let start!: () => void
    const body = createBodyMesh({
      deferTexturesUntil: new Promise<void>((resolve) => {
        start = resolve
      }),
      appearance: {
        surface: { color: '#ffffff' },
        giantClouds: { colorScale: 1.2, maps: { preview: { color: 'color.jpg', optics: 'data.png' } } },
      },
    })
    const cam = new THREE.PerspectiveCamera()
    const { mesh } = body
    const shader = { uniforms: {} } as Parameters<typeof mesh.material.onBeforeCompile>[0]
    const renderer = {} as THREE.WebGLRenderer
    mesh.material.onBeforeCompile(shader, renderer)
    const sun = new THREE.Vector3(1, 0, 0)
    body.update!({ sunDirWorld: sun, etSec: 0, sunLightIntensity: 1.05 })
    const draw = (angle: number) => {
      cam.position.copy(sun).applyAxisAngle(new THREE.Vector3(0, 0, 1), THREE.MathUtils.degToRad(angle))
      cam.updateMatrixWorld()
      mesh.onBeforeRender(renderer, new THREE.Scene(), cam, mesh.geometry, mesh.material, new THREE.Group())
      return (shader.uniforms.phaseGain.value as THREE.Vector3).clone()
    }
    expect(draw(40).y).toBeCloseTo(0.855, 8)
    expect(draw(130).x).toBeGreaterThan(1.2)
    expect(shader.uniforms.energy.value).toBe(0.5)
    body.setGiantDisplay!('clear', true)
    expect(shader.uniforms.calibrated.value).toBe(true)
    expect(shader.uniforms.sampleLayer.value).toBe(4)
    body.dispose()
    start()
    await body.ready
    expect(shader.uniforms.loaded.value).toBe(false)
  })
})
