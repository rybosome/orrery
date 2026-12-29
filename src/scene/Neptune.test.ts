import * as THREE from 'three'
import { afterEach, beforeEach, expect, it, vi } from 'vitest'
import { SOL_SCENE } from '../scenes/sol.js'
import { createBodyMesh } from './BodyMesh.js'
import * as cache from './loadTextureCached.js'

const n = SOL_SCENE.bodies.find((b) => b.id === 'NEPTUNE')!
const releases: (() => void)[] = []
beforeEach(() => {
  vi.useFakeTimers()
  vi.spyOn(console, 'warn').mockImplementation(() => {})
  vi.spyOn(cache, 'loadTextureCached').mockImplementation(async (url, options) => {
    const texture = new THREE.Texture()
    texture.colorSpace = options.colorSpace
    texture.name = url
    const width = url.includes('/full/') ? 4096 : url.includes('/medium/') ? 2048 : 512
    texture.image = { width, height: width / 2 }
    const release = vi.fn()
    releases.push(release)
    return { texture, release }
  })
})
afterEach(() => {
  vi.useRealTimers()
  for (const release of releases.splice(0)) expect(release).toHaveBeenCalledTimes(1)
  vi.restoreAllMocks()
})
function build() {
  const b = createBodyMesh({
    bodyId: n.id,
    appearance: n.style.appearance,
  })
  const shader = { uniforms: {} } as Parameters<typeof b.mesh.material.onBeforeCompile>[0]
  b.mesh.material.onBeforeCompile(shader, {} as THREE.WebGLRenderer)
  return { b, shader, u: shader.uniforms }
}

it('registers 90° east at U=0.75 and samples geographic latitude along the normal', async () => {
  const { b } = build()
  const { normal, uv } = b.mesh.geometry.attributes
  const k = 80 * (256 + 1) + 192
  expect(uv.getX(k)).toBe(0.75)
  expect(normal.getX(k)).toBeCloseTo(0, 6)
  expect(normal.getY(k)).toBeGreaterThan(0)
  const lat = Math.atan2(normal.getZ(k), normal.getY(k))
  expect(lat).toBeLessThan(0)
  expect(uv.getY(k)).toBeCloseTo(0.5 + lat / Math.PI, 6)
  await b.ready
  b.dispose()
})

it('updates only paired textures and preserves optical linearity across the three sizes', async () => {
  const { b, shader, u } = build()
  expect(b.mesh.material.customProgramCacheKey()).toBe('orrery-neptune-v01')
  expect(b.mesh.children).toHaveLength(0)
  expect(shader.fragmentShader).toContain('float veil')
  expect(u.loaded.value).toBe(false)
  await b.ready
  for (const [diameter, lowMemory, level] of [
    [25, false, 'preview'],
    [150, false, 'medium'],
    [704, false, 'full'],
    [704, true, 'medium'],
  ] as const) {
    b.detail!.setView(diameter, true, lowMemory)
    await vi.advanceTimersByTimeAsync(100)
    expect(u.loaded.value).toBe(true)
    const color = u.cloudColor.value as THREE.Texture
    const optics = u.opticalFields.value as THREE.Texture
    expect(color.name).toBe('static/textures/planets/neptune-1989/' + level + '/color.png')
    expect(optics.name).toBe('static/textures/planets/neptune-1989/' + level + '/optics.png')
    expect(color.colorSpace).toBe(THREE.SRGBColorSpace)
    expect(optics.colorSpace).toBe(THREE.NoColorSpace)
    for (const tex of [color, optics]) {
      expect(tex.wrapS).toBe(THREE.RepeatWrapping)
      expect(tex.wrapT).toBe(THREE.ClampToEdgeWrapping)
      expect(tex.generateMipmaps).toBe(true)
      expect(tex.anisotropy).toBe(16)
    }
  }
  b.update!({ sunDirWorld: new THREE.Vector3(0, 1, 0), etSec: 42, sunLightIntensity: 1.05 })
  expect(u.energy.value).toBe(0.5)
  expect(u.toSun.value.toArray()).toEqual([0, 1, 0])
  b.setGiantDisplay!('clear', true)
  expect(u.calibrated.value).toBe(true)
  expect(u.sampleLayer.value).toBe(4)
  b.dispose()
})

it('keeps the featureless fallback if the initial pair fails, or both earlier maps on a failed upgrade', async () => {
  const load = vi.mocked(cache.loadTextureCached)
  load.mockRejectedValueOnce(new Error('preview unavailable'))
  const first = build()
  await first.b.ready
  expect(first.u.loaded.value).toBe(false)
  expect(first.b.mesh.material.color.getHexString()).toBe('92b5c5')
  first.b.dispose()
  const second = build()
  await second.b.ready
  const color = second.u.cloudColor.value,
    optics = second.u.opticalFields.value
  load.mockRejectedValueOnce(new Error('detail unavailable'))
  second.b.detail!.setView(900, true)
  await vi.advanceTimersByTimeAsync(120)
  expect(second.b.detail!.level()).toBe('preview')
  expect(second.u.cloudColor.value).toBe(color)
  expect(second.u.opticalFields.value).toBe(optics)
  second.b.dispose()
})
