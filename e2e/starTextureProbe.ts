import * as THREE from 'three'
import { createStarPostprocessing } from '../src/renderer/createStarPostprocessing.js'

/** Measure repeated teardown without destroying the WebGL context between runs. */
export function measureTextures() {
  const renderer = new THREE.WebGLRenderer()
  renderer.setSize(96, 64)
  renderer.autoClear = false
  const scene = new THREE.Scene()
  const camera = new THREE.PerspectiveCamera()
  const before = renderer.info.memory.textures
  const released: number[] = []
  let active = 0
  try {
    for (let i = 0; i < 6; i++) {
      const pipeline = createStarPostprocessing(renderer, scene, camera, {
        mode: i % 2 ? 'wholeFrame' : 'sunIsolated',
        exposure: 1,
        toneMap: 'none',
        bloom: { radius: 0.1, strength: 0.15, threshold: 1, resolutionScale: 1 },
      })!
      pipeline.resize(96, 64)
      pipeline.render()
      pipeline.update({ toneMap: 'filmic', exposure: 2, bloom: { resolutionScale: 0.5 } })
      pipeline.render()
      active = renderer.info.memory.textures
      pipeline.dispose()
      released.push(renderer.info.memory.textures)
    }
    return { before, active, released }
  } finally {
    renderer.dispose()
  }
}
