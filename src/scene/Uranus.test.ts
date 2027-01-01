import * as THREE from 'three'
import { afterEach, beforeEach, expect, it, vi } from 'vitest'
import { SOL_SCENE } from '../scenes/sol.js'
import { createBodyMesh } from './BodyMesh.js'
import { loadTextureCached, type CachedTextureHandle } from './loadTextureCached.js'
vi.mock('./loadTextureCached.js', () => ({ loadTextureCached: vi.fn(), isTextureCacheClearedError: () => false }))
const request = vi.mocked(loadTextureCached)
const appearance = SOL_SCENE.bodies.find((b) => b.id === 'URANUS')!.style.appearance
const urls = appearance.uranusWeather!
let handles: CachedTextureHandle[]
function mockTexture(url: string) {
  const texture = new THREE.Texture()
  texture.image = { width: 256, height: 128 }
  texture.name = url
  const h = { texture, release: vi.fn() }
  handles.push(h)
  return h
}
const planet = (deferTexturesUntil?: Promise<void>) =>
  createBodyMesh({ bodyId: 'URANUS', appearance, deferTexturesUntil })
function read(body: ReturnType<typeof planet>) {
  const shader = { uniforms: {} } as Parameters<typeof body.mesh.material.onBeforeCompile>[0]
  body.mesh.material.onBeforeCompile(shader, {} as THREE.WebGLRenderer)
  return shader.uniforms
}
beforeEach(() => {
  vi.useFakeTimers()
  handles = []
  request.mockReset().mockImplementation(async (url) => mockTexture(url))
})
afterEach(() => {
  for (const h of handles) expect(h.release).toHaveBeenCalledTimes(1)
  vi.useRealTimers()
  vi.restoreAllMocks()
})

it('keeps Uranus weather linear and registered when swapping levels and hiding its separate rings', async () => {
  const b = planet(),
    u = read(b)
  await b.ready
  expect(b.mesh.children).toHaveLength(1)
  const ring = b.mesh.children[0]
  expect(u.fields.value.name).toBe(urls.preview)
  expect(request).toHaveBeenCalledWith(urls.preview, { colorSpace: THREE.NoColorSpace, highDetail: true })
  expect(u.fields.value).toMatchObject({
    wrapS: THREE.RepeatWrapping,
    wrapT: THREE.ClampToEdgeWrapping,
    generateMipmaps: true,
    minFilter: THREE.LinearMipmapLinearFilter,
  })
  b.setGiantDisplay!('clear', false)
  expect(ring.visible).toBe(false)
  b.detail!.setView(800, true)
  await vi.advanceTimersByTimeAsync(100)
  expect(u.fields.value.name).toBe(urls.full)
  b.setGiantDisplay!('all', false)
  expect(ring.visible).toBe(true)
  b.detail!.setView(800, true, true)
  await vi.advanceTimersByTimeAsync(100)
  expect(u.fields.value.name).toBe(urls.medium)
  b.detail!.setView(1, false)
  expect(u.fields.value.name).toBe(urls.preview)
  expect(request.mock.calls.map(([key]) => key)).not.toContain('static/textures/planets/uranus.png')
  expect(request.mock.calls.map(([key]) => key)).not.toContain(appearance.rings!.textureUrl)
  b.dispose()
  expect(b.mesh.children).toHaveLength(0)
  expect(u.fields.value).toBeNull()
})

it('leaves a lit analytic atmosphere and functioning rings on malformed weather', async () => {
  vi.spyOn(console, 'warn').mockImplementation(() => {})
  request.mockImplementation(async (url) => {
    const h = mockTexture(url)
    if (url === urls.preview) h.texture.image = { width: 128, height: 128 }
    return h
  })
  const b = planet()
  await b.ready
  const u = read(b)
  expect(u.loaded.value).toBe(false)
  expect(u.fields.value).toBeNull()
  expect((b.mesh.children[0] as THREE.Mesh<THREE.RingGeometry, THREE.ShaderMaterial>).material.visible).toBe(true)
  b.update!({ sunDirWorld: new THREE.Vector3(2, 0, 0), etSec: -1e6, sunLightIntensity: 1.05 })
  expect(u.toSun.value.toArray()).toEqual([1, 0, 0])
  expect(u.energy.value).toBe(0.5)
  b.dispose()
})

it('uses the center-to-observer vector even when the globe is off-axis', async () => {
  const b = planet(),
    u = read(b)
  await b.ready
  const camera = new THREE.PerspectiveCamera()
  camera.position.set(10, 0, 0)
  camera.updateMatrixWorld()
  const render = () =>
    b.mesh.onBeforeRender(
      {} as THREE.WebGLRenderer,
      new THREE.Scene(),
      camera,
      b.mesh.geometry,
      b.mesh.material,
      new THREE.Group(),
    )
  b.update!({ sunDirWorld: new THREE.Vector3(1, 0, 0), etSec: 0 })
  render()
  expect(u.oblique.value).toBe(0)
  b.update!({ sunDirWorld: new THREE.Vector3(0, 0, 1), etSec: 0 })
  render()
  expect(u.oblique.value).toBe(1)
  b.dispose()
})

it('does not request deferred weather after disposal', async () => {
  let begin!: () => void
  const b = planet(
    new Promise<void>((resolve) => {
      begin = resolve
    }),
  )
  b.dispose()
  begin()
  await b.ready
  expect(request).not.toHaveBeenCalled()
})
