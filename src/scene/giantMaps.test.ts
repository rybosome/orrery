import * as THREE from 'three'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'

import { createGiantMaps } from './giantMaps.js'
import { loadTextureCached, type CachedTextureHandle } from './loadTextureCached.js'

vi.mock('./loadTextureCached.js', () => ({ loadTextureCached: vi.fn() }))
const load = vi.mocked(loadTextureCached)
const maps = {
  preview: { color: 'p.jpg', optics: 'p.png' },
  medium: { color: 'm.jpg', optics: 'm.png' },
  full: { color: 'f.jpg', optics: 'f.png' },
}

function handle(name: string): CachedTextureHandle {
  const texture = new THREE.Texture()
  texture.name = name
  texture.image = { width: 256, height: 128 }
  return { texture, release: vi.fn() }
}

const loaded: CachedTextureHandle[] = []
const requests = () => load.mock.calls.map(([path]) => path)

function pending() {
  let resolve!: (value: CachedTextureHandle) => void
  const promise = new Promise<CachedTextureHandle>((finish) => {
    resolve = finish
  })
  return { promise, resolve }
}

describe('giant map groups', () => {
  beforeEach(() => {
    vi.useFakeTimers()
    loaded.length = 0
    load.mockReset().mockImplementation(async (path) => {
      const next = handle(path)
      loaded.push(next)
      return next
    })
  })

  afterEach(() => {
    vi.useRealTimers()
    for (const entry of loaded) expect(entry.release).toHaveBeenCalledTimes(1)
    vi.restoreAllMocks()
  })

  it('waits for startup, skips transient focus, and installs both channels in the same invalidation', async () => {
    let start!: () => void
    const deferUntil = new Promise<void>((finish) => {
      start = finish
    })
    const install = vi.fn()
    const invalidate = vi.fn()
    const queue = createGiantMaps({ maps, install, deferUntil, invalidate })
    queue.setView(880, true)
    await vi.advanceTimersByTimeAsync(100)
    expect(requests()).toEqual([])
    start()
    await queue.ready
    expect(requests()).toEqual(['p.jpg', 'p.png'])
    expect(load.mock.calls.map(([, settings]) => settings.colorSpace)).toEqual([
      THREE.SRGBColorSpace,
      THREE.NoColorSpace,
    ])
    expect(loaded[0].texture.wrapS).toBe(THREE.RepeatWrapping)
    expect(loaded[1].texture.wrapT).toBe(THREE.ClampToEdgeWrapping)
    queue.setView(20, false)
    await vi.advanceTimersByTimeAsync(150)
    expect(requests()).toHaveLength(2)
    const wait = pending()
    const optics = handle('f.png')
    load.mockResolvedValueOnce(handle('f.jpg')).mockReturnValueOnce(wait.promise)
    queue.setView(720, true)
    await vi.advanceTimersByTimeAsync(100)
    expect(install).toHaveBeenCalledTimes(1)
    wait.resolve(optics)
    await vi.advanceTimersByTimeAsync(0)
    expect(install).toHaveBeenLastCalledWith(
      { color: expect.objectContaining({ name: 'f.jpg' }), optics: optics.texture },
      'full',
    )
    expect(invalidate).toHaveBeenCalledTimes(2)
    queue.dispose()
    expect(optics.release).toHaveBeenCalledOnce()
  })

  it('keeps focus stable near the thresholds and sheds full maps under memory pressure or defocus', async () => {
    const queue = createGiantMaps({ maps, install: vi.fn() })
    await queue.ready
    async function view(pixels: number, focused: boolean, lowMemory = false) {
      queue.setView(pixels, focused, lowMemory)
      await vi.advanceTimersByTimeAsync(100)
      return queue.level()
    }
    expect(await view(200, false)).toBe('preview')
    expect(await view(200, true)).toBe('medium')
    expect(await view(75, true)).toBe('medium')
    expect(await view(600, true)).toBe('full')
    expect(await view(401, true)).toBe('full')
    queue.setView(300, true)
    queue.setView(300, false)
    expect(queue.level()).toBe('preview')
    expect(loaded[4].release).toHaveBeenCalledOnce()
    expect(await view(350, false)).toBe('medium')
    expect(await view(210, false)).toBe('preview')
    expect(await view(1200, true, true)).toBe('medium')
    expect(await view(1200, true)).toBe('full')
    expect(await view(1200, true, true)).toBe('medium')
    expect(await view(0, true)).toBe('preview')
    queue.dispose()
    queue.dispose()
  })

  it('waits for the regional sRGB atlas before showing full detail, then releases it', async () => {
    const install = vi.fn()
    const queue = createGiantMaps({ maps: { ...maps, full: { ...maps.full, wake: 'atlas.jpg' } }, install })
    await queue.ready
    const wait = pending()
    const atlas = handle('atlas.jpg')
    atlas.texture.image = { width: 2048, height: 2048 }
    load.mockImplementation(async (path) => {
      if (path === 'atlas.jpg') return wait.promise
      const next = handle(path)
      loaded.push(next)
      return next
    })
    queue.setView(550, true)
    await vi.advanceTimersByTimeAsync(100)
    expect(install).toHaveBeenCalledTimes(1)
    expect(requests()).toEqual(['p.jpg', 'p.png', 'f.jpg', 'f.png', 'atlas.jpg'])
    expect(load.mock.calls[4][1].colorSpace).toBe(THREE.SRGBColorSpace)
    wait.resolve(atlas)
    await vi.advanceTimersByTimeAsync(0)
    expect(queue.level()).toBe('full')
    expect(install.mock.calls[1][0].wake).toBe(atlas.texture)
    expect(atlas.texture.wrapS).toBe(THREE.ClampToEdgeWrapping)
    expect(atlas.texture.wrapT).toBe(THREE.ClampToEdgeWrapping)
    queue.setView(0, false)
    expect(install.mock.calls[2][0].wake).toBeUndefined()
    expect(atlas.release).toHaveBeenCalledOnce()
    queue.dispose()
  })

  it('releases color and optics if the atlas fails to decode', async () => {
    const color = handle('p.jpg'),
      optics = handle('p.png')
    load
      .mockResolvedValueOnce(color)
      .mockResolvedValueOnce(optics)
      .mockRejectedValueOnce(new Error('atlas unavailable'))
    const install = vi.fn()
    const queue = createGiantMaps({ maps: { preview: { ...maps.preview, wake: 'bad.jpg' } }, install })
    await expect(queue.ready).rejects.toThrow('atlas unavailable')
    expect(color.release).toHaveBeenCalledOnce()
    expect(optics.release).toHaveBeenCalledOnce()
    expect(install).not.toHaveBeenCalled()
    queue.dispose()
  })

  it('retains a shared optics texture across level changes without invalidating its upload', async () => {
    const optics = handle('m.png').texture
    load.mockImplementation(async (path) => {
      const next = handle(path)
      if (path === 'm.png') next.texture = optics
      loaded.push(next)
      return next
    })
    const queue = createGiantMaps({ maps: { ...maps, full: { ...maps.full, optics: 'm.png' } }, install: vi.fn() })
    await queue.ready
    queue.setView(300, true)
    await vi.advanceTimersByTimeAsync(100)
    const version = optics.version
    queue.setView(650, true)
    await vi.advanceTimersByTimeAsync(100)
    expect(queue.level()).toBe('full')
    expect(optics.version).toBe(version)
    expect(loaded[3].release).toHaveBeenCalledOnce()
    expect(loaded[5].release).not.toHaveBeenCalled()
    queue.dispose()
  })

  it('discards stale uploads and never overlaps two detail fetches', async () => {
    const install = vi.fn()
    const queue = createGiantMaps({ maps, install })
    await queue.ready
    const wait = pending()
    const stale = handle('f.jpg')
    load.mockReturnValueOnce(wait.promise)
    queue.setView(600, true)
    await vi.advanceTimersByTimeAsync(80)
    queue.setView(400, false)
    await vi.advanceTimersByTimeAsync(100)
    expect(requests()).toEqual(['p.jpg', 'p.png', 'f.jpg', 'f.png'])
    wait.resolve(stale)
    await vi.advanceTimersByTimeAsync(100)
    expect(stale.release).toHaveBeenCalledOnce()
    expect(install.mock.calls.map(([, level]) => level)).toEqual(['preview', 'medium'])
    queue.dispose()
  })

  it('retains a complete pair after a partial failure and retries only on a fresh approach', async () => {
    const warn = vi.spyOn(console, 'warn').mockImplementation(() => {})
    const queue = createGiantMaps({ maps, install: vi.fn() })
    await queue.ready
    queue.setView(250, true)
    await vi.advanceTimersByTimeAsync(100)
    load.mockRejectedValueOnce(new Error('image failed'))
    queue.setView(600, true)
    await vi.advanceTimersByTimeAsync(1000)
    expect(queue.level()).toBe('medium')
    expect(warn).toHaveBeenCalledOnce()
    expect(loaded[4].release).toHaveBeenCalledOnce()
    expect(requests()).toHaveLength(6)
    queue.setView(250, true)
    queue.setView(600, true)
    await vi.advanceTimersByTimeAsync(100)
    expect(queue.level()).toBe('full')
    queue.dispose()
  })

  it('releases both siblings after disposal during decode, without repainting', async () => {
    const install = vi.fn()
    const wait = pending()
    const late = handle('p.jpg')
    load.mockReturnValueOnce(wait.promise)
    const queue = createGiantMaps({ maps, install })
    await vi.advanceTimersByTimeAsync(0)
    queue.dispose()
    wait.resolve(late)
    await queue.ready
    expect(late.release).toHaveBeenCalledOnce()
    expect(install).not.toHaveBeenCalled()
  })

  it('rejects an invalid initial pair without leaking the other handle', async () => {
    const broken = handle('p.png')
    broken.texture.image = { width: 180, height: 180 }
    load.mockResolvedValueOnce(broken)
    const queue = createGiantMaps({ maps, install: vi.fn() })
    await expect(queue.ready).rejects.toThrow('2:1')
    expect(broken.release).toHaveBeenCalledOnce()
    queue.dispose()
  })

  it('adds a clamped linear survey only for sustained close focus with adequate memory', async () => {
    const install = vi.fn()
    const queue = createGiantMaps({
      maps: { ...maps, full: { ...maps.medium, survey: 'crossing.png' } },
      fullDiameterPx: 1152,
      install,
    })
    await queue.ready
    for (const [pixels, focused, low] of [
      [1151, true, false],
      [1400, true, true],
      [1600, false, false],
    ] as const) {
      queue.setView(pixels, focused, low)
      await vi.advanceTimersByTimeAsync(100)
      expect(queue.level()).toBe('medium')
      expect(requests()).not.toContain('crossing.png')
    }
    queue.setView(1200, true)
    await vi.advanceTimersByTimeAsync(100)
    expect(queue.level()).toBe('full')
    const survey = install.mock.calls.at(-1)![0].survey
    expect(survey.wrapS).toBe(THREE.ClampToEdgeWrapping)
    expect(survey.wrapT).toBe(THREE.ClampToEdgeWrapping)
    expect(load).toHaveBeenCalledWith('crossing.png', { colorSpace: THREE.NoColorSpace, highDetail: true })
    queue.setView(870, true)
    await vi.advanceTimersByTimeAsync(100)
    expect(queue.level()).toBe('full')
    queue.setView(800, true)
    await vi.advanceTimersByTimeAsync(100)
    expect(queue.level()).toBe('medium')
    expect(install.mock.calls.at(-1)![0].survey).toBeUndefined()
    queue.dispose()
    for (const h of loaded) expect(h.release).toHaveBeenCalledOnce()
  })

  it('retains global detail when a direct approach cannot load its survey', async () => {
    const warn = vi.spyOn(console, 'warn').mockImplementation(() => {})
    const queue = createGiantMaps({
      maps: { ...maps, full: { ...maps.medium, survey: 'crossing.png' } },
      install: vi.fn(),
    })
    await queue.ready
    queue.setView(1800, true)
    await vi.advanceTimersByTimeAsync(90)
    expect(queue.level()).toBe('medium')
    load.mockImplementation(async (path) => {
      if (path === 'crossing.png') throw new Error('offline')
      const item = handle(path)
      loaded.push(item)
      return item
    })
    await vi.advanceTimersByTimeAsync(1000)
    expect(queue.level()).toBe('medium')
    expect(warn).toHaveBeenCalledOnce()
    expect(requests().filter((p) => p === 'crossing.png')).toHaveLength(1)
    queue.dispose()
    for (const h of loaded) expect(h.release).toHaveBeenCalledOnce()
    warn.mockRestore()
  })
})
