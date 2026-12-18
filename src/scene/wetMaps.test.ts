import * as THREE from 'three'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { loadTextureCached, type CachedTextureHandle } from './loadTextureCached.js'
import { createWetMaps } from './wetMaps.js'

vi.mock('./loadTextureCached.js', () => ({ loadTextureCached: vi.fn() }))
const load = vi.mocked(loadTextureCached)
const fields = [
  'albedo.jpg',
  'normal.jpg',
  'roughness.png',
  'water.png',
  'low.png',
  'high.png',
  'low-normal.jpg',
  'high-normal.jpg',
]
const mips = Object.fromEntries(fields.map((file) => ['e-' + file, 'preview/' + file + '.png']))
const handles: CachedTextureHandle[] = []
function make(url: string) {
  const texture = new THREE.Texture()
  texture.name = url
  texture.image = { width: 512, height: url.includes('strait-') ? 512 : 256 }
  const handle = { texture, release: vi.fn() }
  handles.push(handle)
  return handle
}
function create() {
  return createWetMaps({ prefix: 'e-', adaptive: true, mips })
}
function delayed() {
  let resolve!: (h: CachedTextureHandle) => void
  const promise = new Promise<CachedTextureHandle>((accept) => {
    resolve = accept
  })
  return { promise, resolve }
}
describe('two-deck ocean maps', () => {
  beforeEach(() => {
    vi.useFakeTimers()
    load.mockReset().mockImplementation(async (url) => make(url))
    handles.length = 0
  })
  afterEach(() => {
    vi.restoreAllMocks()
    vi.useRealTimers()
  })

  it('holds the preview until every global field is ready, even if focus arrives first', async () => {
    const last = delayed()
    load.mockImplementation(async (url) => (url === 'e-high-normal.jpg' ? last.promise : make(url)))
    const { detail, wetLevel, wetInset, samplers } = create()
    detail.setView(800, true)
    await detail.ready
    expect(wetLevel.value).toBe(1)
    await vi.advanceTimersByTimeAsync(120)
    expect(load).toHaveBeenCalledTimes(16)
    expect(samplers.wetWater.value?.name).toBe('preview/water.png.png')
    expect(samplers.highSlope.value?.name).toBe('preview/high-normal.jpg.png')
    last.resolve(make('e-high-normal.jpg'))
    await vi.advanceTimersByTimeAsync(1)
    expect(detail.level()).toBe('full')
    expect(samplers.highSlope.value?.name).toBe('e-high-normal.jpg')
    expect(samplers.wetWater.value?.name).toBe('e-water.png')
    expect(wetInset.value).toBe(0)
    expect(samplers.wetAlbedo.value?.wrapS).toBe(THREE.RepeatWrapping)
    detail.dispose()
    for (const handle of handles) expect(handle.release).toHaveBeenCalledTimes(1)
  })

  it('uses linear data, separates the survey and releases detail with hysteresis', async () => {
    const { detail, wetLevel, wetInset, samplers } = create()
    await detail.ready
    detail.setView(1400, true, true)
    await vi.runAllTimersAsync()
    expect(load).toHaveBeenCalledTimes(8)
    detail.setView(1400, true)
    await vi.runAllTimersAsync()
    expect(wetInset.value).toBe(6)
    expect(samplers.straitAlbedo.value?.wrapS).toBe(THREE.ClampToEdgeWrapping)
    expect(samplers.straitLow.value?.name).toBe('e-strait-low.png')
    expect(samplers.straitSlope.value?.name).toBe('e-strait-high-normal.jpg')
    for (const [url, opts] of load.mock.calls) {
      expect(opts.colorSpace).toBe(url.includes('albedo') ? THREE.SRGBColorSpace : THREE.NoColorSpace)
    }
    detail.setView(1100, true)
    expect(wetInset.value).toBe(6)
    detail.setView(959, true)
    expect(wetInset.value).toBe(0)
    expect(samplers.straitWater.value).toBeNull()
    detail.setView(100, true)
    expect(wetLevel.value).toBe(2)
    detail.setView(87, true)
    expect(wetLevel.value).toBe(1)
    detail.setView(1500, true)
    detail.setView(1500, false)
    await vi.runAllTimersAsync()
    expect(load).toHaveBeenCalledTimes(22)
    detail.dispose()
    for (const handle of handles) expect(handle.release).toHaveBeenCalledTimes(1)
  })

  it('keeps all six regional bindings empty if a middle channel fails and retries only on return', async () => {
    vi.spyOn(console, 'warn').mockImplementation(() => {})
    const { detail, wetInset, samplers } = create()
    await detail.ready
    load.mockImplementation(async (url) => {
      if (url === 'e-strait-water.png') throw Error('missing water')
      return make(url)
    })
    detail.setView(1500, true)
    await vi.runAllTimersAsync()
    expect(wetInset.value).toBe(0)
    expect(samplers.straitHigh.value).toBeNull()
    expect(samplers.wetWater.value?.name).toBe('e-water.png')
    expect(load).toHaveBeenCalledTimes(22)
    for (const handle of handles.slice(16)) expect(handle.release).toHaveBeenCalledOnce()
    load.mockImplementation(async (url) => make(url))
    detail.setView(500, true)
    detail.setView(1500, true)
    await vi.runAllTimersAsync()
    expect(wetInset.value).toBe(6)
    detail.dispose()
  })

  it('drops late global maps on loss of focus and releases outstanding handles on disposal', async () => {
    const { detail, wetLevel, samplers } = create()
    await detail.ready
    for (const dispose of [false, true]) {
      const slow = delayed()
      load.mockImplementationOnce(() => slow.promise)
      detail.setView(1400, true)
      await vi.advanceTimersByTimeAsync(100)
      if (dispose) detail.dispose()
      else detail.setView(1400, false)
      slow.resolve(make('e-albedo.jpg'))
      await vi.runAllTimersAsync()
      expect(wetLevel.value).toBe(1)
      expect(samplers.wetAlbedo.value?.name).toBe(dispose ? undefined : 'preview/albedo.jpg.png')
    }
    expect(load).toHaveBeenCalledTimes(24)
    for (const handle of handles) expect(handle.release).toHaveBeenCalledTimes(1)
  })

  it('retains the coarse atlas on malformed full input without retrying each frame', async () => {
    vi.spyOn(console, 'warn').mockImplementation(() => {})
    const { detail, wetLevel } = create()
    await detail.ready
    load.mockImplementationOnce(async (url) => {
      const bad = make(url)
      bad.texture.image.width = 253
      return bad
    })
    detail.setView(600, true)
    await vi.runAllTimersAsync()
    detail.setView(610, true)
    await vi.runAllTimersAsync()
    expect(wetLevel.value).toBe(1)
    expect(load).toHaveBeenCalledTimes(16)
    for (const handle of handles.slice(8)) expect(handle.release).toHaveBeenCalledOnce()
    detail.dispose()
  })
})
