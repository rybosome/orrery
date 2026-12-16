import { MathUtils, Points, ShaderMaterial, Vector3 } from 'three'
import { expect, test, vi } from 'vitest'

import { getSceneDefinition } from '../scenes/sceneCatalog.js'
import { TRAPPIST1_SCENE } from '../scenes/trappist1.js'
import { createSkydome } from './Skydome.js'
import { createStarfield } from './Starfield.js'

const sky = TRAPPIST1_SCENE.viewer.sky

test('the TRAPPIST-1 dome puts Earth (+Z) at the opposite Galactic latitude', () => {
  expect(getSceneDefinition('sol')?.viewer.sky).toBeUndefined()
  expect(sky.seed).not.toBe(1337)
  const dome = createSkydome(sky)
  try {
    const material = dome.object.material as ShaderMaterial
    const pole = material.uniforms.uGalacticNorth.value as Vector3
    expect(pole.length()).toBeCloseTo(1)
    expect(MathUtils.radToDeg(Math.asin(pole.z))).toBeCloseTo(56.64891, 5)
    expect(MathUtils.radToDeg(Math.atan2(pole.x, pole.y))).toBeCloseTo(40)
  } finally {
    dome.dispose()
  }
})

test('bright stars follow the same plane and toggling twinkle preserves their positions and colors', () => {
  // Only the point sprite needs a canvas. Inspect the actual generated buffers.
  const context = {
    clearRect: vi.fn(),
    fillRect: vi.fn(),
    createRadialGradient: () => ({ addColorStop: vi.fn() }),
  }
  vi.stubGlobal('document', { createElement: () => ({ getContext: () => context }) })
  const still = createStarfield({ ...sky, twinkle: false })
  const moving = createStarfield({ ...sky, twinkle: true })
  try {
    const direction = new Vector3()
    for (const [index, layer] of still.object.children.entries()) {
      const { position, color } = (layer as Points).geometry.attributes
      const animated = (moving.object.children[index] as Points).geometry.attributes
      expect(position.array).toEqual(animated.position.array)
      expect(color.array).toEqual(animated.color.array)
      let near = 0,
        far = 0,
        nearCount = 0,
        farCount = 0
      for (let i = 0; i < position.count; i++) {
        direction.fromBufferAttribute(position, i).normalize()
        const distance = Math.abs(direction.dot(sky.galacticNorth))
        if (distance < 0.1) {
          near += color.getY(i)
          nearCount++
        } else if (distance > 0.7) {
          far += color.getY(i)
          farCount++
        }
      }
      expect(near / nearCount).toBeGreaterThan(far / farCount)
    }
  } finally {
    still.dispose()
    moving.dispose()
    vi.unstubAllGlobals()
  }
})
