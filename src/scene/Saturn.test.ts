import * as THREE from 'three'
import { afterEach, beforeEach, expect, it, vi } from 'vitest'
import { createBodyMesh } from './BodyMesh.js'
import { SOL_SCENE } from '../scenes/sol.js'
import * as cache from './loadTextureCached.js'

import type { GiantAppearance } from './GiantClouds.js'
import { RADIANCE_LAYER } from '../renderLayers.js'
// Keep the renderer tests independent of the current art release.
function level(path: string) {
  return { color: path + '/color.jpg', optics: path + '/optics.jpg', beam: path + '/rings.png' }
}
const saturnClouds: GiantAppearance = {
  colorScale: 1.2,
  maps: { preview: level('preview'), medium: level('medium'), full: level('full') },
}
const appearance = (id: string) => {
  const a = SOL_SCENE.bodies.find((b) => b.id === id)!.style.appearance
  return id === 'SATURN' ? { ...a, giantClouds: saturnClouds } : a
}
const ringURL = saturnClouds.maps.preview.beam!
const handles: cache.CachedTextureHandle[] = []
const fakeHandle = (path: string) => {
  const texture = new THREE.Texture()
  texture.image = path.endsWith('rings.png') ? { width: 256, height: 68 } : { width: 256, height: 128 }
  const h = { texture, release: vi.fn() }
  handles.push(h)
  return h
}
function body(bodyId = 'SATURN', deferTexturesUntil?: Promise<void>) {
  return createBodyMesh({ bodyId, appearance: appearance(bodyId), deferTexturesUntil })
}
type Body = ReturnType<typeof body>
function ring(b: Body) {
  return b.mesh.children[0] as THREE.Mesh<THREE.RingGeometry, THREE.MeshStandardMaterial>
}
function compile(b: Body) {
  const shader = { uniforms: {} } as Parameters<typeof b.mesh.material.onBeforeCompile>[0]
  b.mesh.material.onBeforeCompile(shader, {} as THREE.WebGLRenderer)
  return shader
}
function barrier() {
  let finish!: () => void
  const pending = new Promise<void>((resolve) => {
    finish = resolve
  })
  return { pending, finish }
}
beforeEach(() => {
  vi.useFakeTimers()
  vi.spyOn(cache, 'loadTextureCached').mockImplementation(async (path) => fakeHandle(path))
  vi.spyOn(console, 'warn').mockImplementation(() => {})
})
afterEach(() => {
  vi.useRealTimers()
  for (const h of handles.splice(0)) expect(h.release).toHaveBeenCalledTimes(1)
  vi.restoreAllMocks()
})

it('keeps a single body-fixed frame and independent program variants under scale, roll and time changes', async () => {
  const start = barrier(),
    b = body('SATURN', start.pending),
    r = ring(b)
  const { mesh } = b
  await vi.advanceTimersByTimeAsync(1)
  expect(handles).toHaveLength(0)
  start.finish()
  await b.ready
  expect(r.parent).toBe(mesh)
  expect(r.layers.isEnabled(RADIANCE_LAYER)).toBe(true)
  expect(r.material.side).toBe(THREE.DoubleSide)
  expect(r.material.premultipliedAlpha).toBe(true)
  expect(r.material.forceSinglePass).toBe(true)
  expect(r.geometry.parameters.outerRadius * 58232).toBeCloseTo(141500, 6)
  const stages = [mesh, r, mesh.children[1] as THREE.Mesh]
  expect(new Set(stages.map((o) => (o.material as THREE.Material).customProgramCacheKey())).size).toBe(3)
  const { uniforms } = compile(b)
  expect(uniforms.beam.value.generateMipmaps).toBe(false)
  const L = new THREE.Vector3(0, 1, 0)
  b.update!({ etSec: 0, sunDirWorld: L, sunDistanceKm: 1.4e9 })
  L.set(0, 0, 1)
  const camera = new THREE.PerspectiveCamera()
  const scene = new THREE.Scene()
  mesh.rotation.z = Math.PI / 2
  mesh.position.set(12, 41, 5)
  for (const scale of [0.01, 1, 200]) {
    mesh.scale.setScalar(scale)
    mesh.updateMatrixWorld()
    camera.position.copy(mesh.position).add(new THREE.Vector3(0, ((scale * 60268) / 58232) * 7, 0))
    camera.updateMatrixWorld()
    mesh.onBeforeRender({} as THREE.WebGLRenderer, scene, camera, mesh.geometry, mesh.material, new THREE.Group())
    expect(uniforms.eye.value.distanceTo(new THREE.Vector3(7, 0, 0))).toBeLessThan(1e-9)
    expect(uniforms.sun.value.distanceTo(new THREE.Vector3(1, 0, 0))).toBeLessThan(1e-9)
    expect(uniforms.solarRadius.value).toBeCloseTo(695700 / 1.4e9, 10)
  }
  const disposals = [
    vi.spyOn(mesh.geometry, 'dispose'),
    vi.spyOn(r.geometry, 'dispose'),
    ...stages.map((o) => vi.spyOn(o.material as THREE.Material, 'dispose')),
  ]
  b.dispose()
  b.dispose()
  expect(mesh.children).toHaveLength(0)
  for (const d of disposals) expect(d).toHaveBeenCalledOnce()
})

it('keeps the ring-only field visible without enlarging the disk used for detail selection', async () => {
  const b = body()
  await b.ready
  const camera = new THREE.PerspectiveCamera(30, 1, 1, 1_000_000)
  camera.position.z = 4 * 60268
  camera.rotateY(THREE.MathUtils.degToRad(-36))
  camera.updateMatrixWorld()
  const frustum = new THREE.Frustum().setFromProjectionMatrix(
    new THREE.Matrix4().multiplyMatrices(camera.projectionMatrix, camera.matrixWorldInverse),
  )
  const origin = new THREE.Vector3()
  expect(frustum.intersectsSphere(new THREE.Sphere(origin, 60268))).toBe(false)
  expect(frustum.containsPoint(new THREE.Vector3(133584, 0, 0))).toBe(true)
  expect(b.detailExtentKm).toBeCloseTo(ring(b).geometry.parameters.outerRadius * 58232)
  expect(frustum.intersectsSphere(new THREE.Sphere(origin, b.detailExtentKm))).toBe(true)
  b.dispose()
})

it('the slow annulus holds combined readiness until its coverage is available', async () => {
  const gate = barrier()
  vi.mocked(cache.loadTextureCached).mockImplementation(async (path) => {
    if (path === ringURL) await gate.pending
    return fakeHandle(path)
  })
  const b = body()
  const ready = vi.fn()
  b.ready.then(ready)
  await vi.advanceTimersByTimeAsync(0)
  expect(ring(b).visible).toBe(false)
  expect(ready).not.toHaveBeenCalled()
  gate.finish()
  await b.ready
  expect(ring(b).visible).toBe(true)
  expect(ready).toHaveBeenCalledOnce()
  b.dispose()
})

it('retries a transient load and keeps all three fields together after a detail failure', async () => {
  vi.mocked(cache.loadTextureCached).mockRejectedValueOnce(new Error('interrupted startup'))
  const b = body()
  await b.ready
  const first = compile(b).uniforms.beam.value
  expect(first).toBeTruthy()
  vi.mocked(cache.loadTextureCached).mockImplementation(async (path) => {
    const h = fakeHandle(path)
    if (path.endsWith('full/rings.png')) h.texture.image = { width: 512, height: 34 }
    return h
  })
  b.detail!.setView(600, true)
  await vi.advanceTimersByTimeAsync(100)
  expect(compile(b).uniforms.beam.value).toBe(first)
  expect(b.mesh.userData.mapLevel).toBe('preview')
  expect(console.warn).toHaveBeenCalledOnce()
  b.dispose()
})

it('can recreate after persistent profile failure without orphaning siblings', async () => {
  vi.mocked(cache.loadTextureCached).mockImplementation(async (path) => {
    if (path === ringURL) throw new Error('offline')
    return fakeHandle(path)
  })
  const b = body()
  await b.ready
  await expect(b.detail!.ready).rejects.toThrow('offline')
  expect(ring(b).visible).toBe(false)
  b.dispose()
  vi.mocked(cache.loadTextureCached).mockImplementation(async (p) => fakeHandle(p))
  const recovered = body()
  await recovered.ready
  expect(ring(recovered).visible).toBe(true)
  recovered.dispose()
})

it('releases all late handles after disposing the entire body during decode', async () => {
  const gate = barrier()
  vi.mocked(cache.loadTextureCached).mockImplementation(async (path) => {
    await gate.pending
    return fakeHandle(path)
  })
  const b = body()
  const r = ring(b)
  await vi.advanceTimersByTimeAsync(0)
  b.dispose()
  gate.finish()
  await b.ready
  expect(r.visible).toBe(false)
  expect(r.parent).toBeNull()
  expect(handles.length).toEqual(3)
})

it('preserves diagnostics and separate program identities while repeatedly evicting full maps', async () => {
  const a = body(),
    j = body('JUPITER'),
    u = body('URANUS')
  await Promise.all([a.ready, j.ready, u.ready])
  expect(compile(a).fragmentShader).toContain('Footprint footprint')
  expect(compile(j).fragmentShader).not.toContain('Footprint footprint')
  expect(j.mesh.children).toHaveLength(0)
  expect(j.mesh.material.customProgramCacheKey()).toBe('orrery-giant-atmosphere-v1')
  expect(a.mesh.material.customProgramCacheKey()).not.toBe(j.mesh.material.customProgramCacheKey())
  expect(u.detail?.level()).toBe('preview')
  expect(u.mesh.material.customProgramCacheKey()).toBe('orrery-uranus-2022-v1')
  const r = ring(a)
  for (let n = 0; n < 16; n++) {
    const [near, far] = n % 2 ? [a, j] : [j, a]
    near.detail!.setView(700, true)
    far.detail!.setView(2, false)
    await vi.advanceTimersByTimeAsync(100)
    expect(near.mesh.userData.mapLevel).toBe('full')
    expect(far.mesh.userData.mapLevel).toBe('preview')
    expect(compile(j).uniforms.hasWake.value).toBe(near === j)
    expect(compile(a).uniforms.beam.value).toBeTruthy()
    expect(r.visible).toBe(true)
    expect(ring(u).material.visible).toBe(true)
  }
  a.setGiantDisplay!('ringShadow', true)
  expect(r.material.visible).toBe(false)
  a.setGiantDisplay!('planetShadow', false)
  expect(r.material.visible).toBe(true)
  expect(a.mesh.material.visible).toBe(false)
  a.setGiantDisplay!('opticalDepth', true)
  expect(compile(a).uniforms.sampleLayer.value).toBe(7)
  expect(compile(j).uniforms.sampleLayer.value).toBe(0)
  a.dispose()
  j.dispose()
  u.dispose()
})
