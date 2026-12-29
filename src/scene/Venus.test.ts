import * as THREE from 'three'
import { afterEach, beforeEach, expect, it, vi } from 'vitest'
import { RADIANCE_LAYER } from '../renderLayers.js'
import { SOL_SCENE } from '../scenes/sol.js'
import { VENUS_CLOUD_RADIUS_KM, venusMaps } from '../scenes/venus.js'
import { createBodyMesh } from './BodyMesh.js'
import { VENUS_WEATHER_ET, venusFlow, venusPhaseGain } from './Venus.js'
import * as cache from './loadTextureCached.js'

const venus = SOL_SCENE.bodies.find((b) => b.id === 'VENUS')!
const handles: cache.CachedTextureHandle[] = []
const load = async () => {
  const texture = new THREE.Texture()
  texture.image = { width: 512, height: 256 }
  const handle = { texture, release: vi.fn() }
  handles.push(handle)
  return handle
}
function setup() {
  const body = createBodyMesh({ bodyId: venus.id, appearance: venus.style.appearance })
  const shader = { uniforms: {} } as Parameters<typeof body.mesh.material.onBeforeCompile>[0]
  body.mesh.material.onBeforeCompile(shader, {} as THREE.WebGLRenderer)
  return { ...body, shader, uniforms: shader.uniforms }
}
beforeEach(() => {
  vi.useFakeTimers()
  vi.spyOn(cache, 'loadTextureCached').mockImplementation(load)
})
afterEach(() => {
  vi.useRealTimers()
  for (const handle of handles.splice(0)) expect(handle.release).toHaveBeenCalledOnce()
  vi.restoreAllMocks()
})

it('keeps the cloud shell, solar radius and inverse-square energy independent of visual scale', async () => {
  const { mesh, ready, update, uniforms, dispose } = setup()
  expect(venus.body).toBe(2)
  expect(venus.naifIds?.body).toBe(299)
  expect(venus.bodyFixedFrame).toBe('IAU_VENUS')
  expect(venus.style.radiusKm).toBe(6051.8)
  expect(venus.style.appearance.surface.texture).toBeUndefined()
  expect(mesh.layers.isEnabled(RADIANCE_LAYER)).toBe(true)
  expect(mesh.material.premultipliedAlpha).toBe(true)
  expect(mesh.material.map).toBeNull()
  expect(uniforms.loaded.value).toBe(false)
  await ready
  const camera = new THREE.PerspectiveCamera()
  const scene = new THREE.Scene()
  mesh.position.set(-3, 5, 8)
  mesh.rotation.z = Math.PI / 2
  const toSun = new THREE.Vector3(-Math.sin((40 * Math.PI) / 180), Math.cos((40 * Math.PI) / 180), 0)
  for (const scale of [0.001, 1, 800]) {
    mesh.scale.setScalar(scale)
    mesh.updateMatrixWorld()
    camera.position.copy(mesh.position).add(new THREE.Vector3(0, (3 * scale * VENUS_CLOUD_RADIUS_KM) / 6051.8, 0))
    camera.updateMatrixWorld()
    update!({ sunDirWorld: toSun, sunDistanceKm: 108000000, etSec: VENUS_WEATHER_ET })
    mesh.onBeforeRender(
      { capabilities: { maxTextureSize: 4096 } } as THREE.WebGLRenderer,
      scene,
      camera,
      mesh.geometry,
      mesh.material,
      new THREE.Group(),
    )
    expect(uniforms.phaseDeg.value).toBeCloseTo(40, 8)
    expect(uniforms.eye.value.distanceTo(new THREE.Vector3(3, 0, 0))).toBeLessThan(1e-9)
    expect(uniforms.solarRadius.value).toBeCloseTo(695700 / 108000000, 10)
    const original = uniforms.energy.value
    update!({ sunDirWorld: toSun, sunDistanceKm: 216000000, etSec: 0 })
    expect(uniforms.energy.value).toBeCloseTo(original / 4, 10)
  }
  dispose()
  dispose()
})

it('traces a westward wind without integrating or aliasing long time jumps', () => {
  const flow = (h: number) => venusFlow(VENUS_WEATHER_ET + 3600 * h, new THREE.Vector4())
  const one = flow(1)
  expect(one.x * 360).toBeCloseTo(3.325, 12)
  expect(one.y / one.x).toBeCloseTo(0.833, 12)
  expect(flow(-1).add(one).length()).toBeLessThan(1e-12)
  for (const h of [-1e6, 1e6, -6, 0, 1]) {
    const f = flow(h)
    expect(Math.abs(f.x)).toBeLessThan(1)
    expect(Math.abs(f.z)).toBeLessThan(0.64)
    expect(Math.abs(f.w)).toBeLessThan(0.158)
  }
  expect(flow(1)).toEqual(one)
  expect(flow(0).length()).toBe(0)
})

it('retains the reference gain through the measured phases and bounds conjunction', () => {
  expect(venusPhaseGain(40)).toBeCloseTo(0.89038349, 6)
  expect(venusPhaseGain(135)).toBeCloseTo(2.018563, 6)
  expect(venusPhaseGain(155)).toBeCloseTo(5.113355, 6)
  expect(venusPhaseGain(180)).toBe(venusPhaseGain(160))
})

it('stages the two data maps together, rejects an interrupted promotion and evicts at low memory', async () => {
  const { detail, mesh, uniforms, ready, dispose } = setup()
  await ready
  expect(mesh.userData.mapLevel).toBe('preview')
  for (const [, options] of vi.mocked(cache.loadTextureCached).mock.calls)
    expect(options.colorSpace).toBe(THREE.NoColorSpace)
  detail!.setView(150, true)
  await vi.advanceTimersByTimeAsync(100)
  expect(handles.length).toBe(2)
  detail!.setView(500, true)
  let complete!: () => void
  const barrier = new Promise<void>((resolve) => {
    complete = resolve
  })
  vi.mocked(cache.loadTextureCached).mockImplementationOnce(async () => {
    await barrier
    return load()
  })
  await vi.advanceTimersByTimeAsync(100)
  detail!.setView(0, false)
  complete()
  await vi.advanceTimersByTimeAsync(100)
  expect(uniforms.weather.value).toBe(handles[0].texture)
  expect(uniforms.optical.value).toBe(handles[1].texture)
  detail!.setView(500, true)
  await vi.advanceTimersByTimeAsync(100)
  expect(mesh.userData.mapLevel).toBe('full')
  detail!.setView(500, true, true)
  expect(mesh.userData.mapLevel).toBe('preview')
  expect(uniforms.weather.value).toBe(handles[0].texture)
  dispose()
})

it('retries a failed startup group once, keeping a single active pair', async () => {
  vi.mocked(cache.loadTextureCached).mockRejectedValueOnce(new Error('interrupted'))
  const { ready, uniforms, dispose } = setup()
  await ready
  expect(vi.mocked(cache.loadTextureCached).mock.calls.map(([s]) => s)).toEqual([
    venusMaps.preview.color,
    venusMaps.preview.optics,
    venusMaps.preview.color,
    venusMaps.preview.optics,
  ])
  expect(handles[0].release).toHaveBeenCalledOnce()
  expect(uniforms.loaded.value).toBe(true)
  dispose()
})
