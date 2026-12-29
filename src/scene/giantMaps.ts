import * as THREE from 'three'
import { loadTextureCached } from './loadTextureCached.js'

/** Aligned color and linear optics, with optional sRGB wake, linear survey or angular ring table. */
export type GiantMapLevel = { color: string; optics: string; wake?: string; beam?: string; survey?: string }
export type GiantMaps = { preview: GiantMapLevel; medium?: GiantMapLevel; full?: GiantMapLevel }
export type GiantTextures = {
  color: THREE.Texture
  optics: THREE.Texture
  wake?: THREE.Texture
  beam?: THREE.Texture
  survey?: THREE.Texture
}
type Level = keyof GiantMaps
type Group<T> = { textures: T; release: () => void }

async function loadGroup(urls: GiantMapLevel, linearColor = false): Promise<Group<GiantTextures>> {
  // A failed sibling must not strand a successful handle, even when it resolves last.
  const loads = [
    loadTextureCached(urls.color, {
      colorSpace: linearColor ? THREE.NoColorSpace : THREE.SRGBColorSpace,
      highDetail: true,
    }),
    loadTextureCached(urls.optics, { colorSpace: THREE.NoColorSpace, highDetail: true }),
  ]
  if (urls.wake) loads.push(loadTextureCached(urls.wake, { colorSpace: THREE.SRGBColorSpace, highDetail: true }))
  if (urls.survey) loads.push(loadTextureCached(urls.survey, { colorSpace: THREE.NoColorSpace, highDetail: true }))
  if (urls.beam) loads.push(loadTextureCached(urls.beam, { colorSpace: THREE.NoColorSpace, highDetail: true }))
  const results = await Promise.allSettled(loads)
  const handles = results.flatMap((result) => (result.status === 'fulfilled' ? [result.value] : []))
  const release = () => {
    for (const handle of handles) handle.release()
  }
  const failed = results.find((result) => result.status === 'rejected')
  if (failed) {
    release()
    throw failed.reason
  }
  const textures: GiantTextures = {
    color: handles[0].texture,
    optics: handles[1].texture,
    wake: urls.wake ? handles[2].texture : undefined,
    survey: urls.survey ? handles[urls.wake ? 3 : 2].texture : undefined,
    beam: urls.beam ? handles.at(-1)!.texture : undefined,
  }
  const { beam } = textures
  if (beam) {
    const w = beam.image?.width
    if (!w || w < 128 || w > 8192 || (w & (w - 1)) !== 0 || beam.image.height !== 68) {
      release()
      throw new Error('Invalid angular ring table')
    }
    if (beam.generateMipmaps || beam.minFilter !== THREE.LinearFilter) {
      beam.generateMipmaps = false
      beam.minFilter = beam.magFilter = THREE.LinearFilter
      beam.needsUpdate = true
    }
  }
  for (const key of ['color', 'optics', 'wake', 'survey'] as const) {
    const texture = textures[key]
    if (!texture) continue
    const atlas = key === 'wake'
    if (
      !texture.image?.width ||
      !texture.image.height ||
      (!atlas && texture.image.width !== 2 * texture.image.height)
    ) {
      release()
      throw new Error(atlas ? 'Invalid wake atlas' : 'Giant color, optics and surveys each require a 2:1 map')
    }
    const wrapS = atlas || key === 'survey' ? THREE.ClampToEdgeWrapping : THREE.RepeatWrapping
    // A shared optics field can remain live across medium and full swaps.
    if (texture.wrapS !== wrapS || texture.wrapT !== THREE.ClampToEdgeWrapping || texture.anisotropy !== 16) {
      texture.wrapS = wrapS
      texture.wrapT = THREE.ClampToEdgeWrapping
      texture.anisotropy = 16
      texture.needsUpdate = true
    }
  }
  return { textures, release }
}

/** Keep the tiny group resident, with at most one detail request in flight per body.
 * All samplers change on the same frame. No fetch starts from a transient focus.
 */
export function createGiantMaps(options: {
  maps: GiantMaps
  /** Wide-range linear fields, such as the Venus cloud pair. */
  linearColor?: boolean
  fullDiameterPx?: number
  install: (textures: GiantTextures, level: Level) => void
  deferUntil?: Promise<void>
  invalidate?: () => void
}) {
  return createMapLevels({
    ...options,
    load: (urls: GiantMapLevel) => loadGroup(urls, options.linearColor),
    stageMedium: !!options.maps.full?.survey,
    retryPreview: !!options.maps.preview.beam || !!options.linearColor,
  })
}

/** Shared tier selection and lifetime for paired giant maps and packed fields. */
export function createMapLevels<M, T>(options: {
  maps: { preview: M; medium?: M; full?: M }
  load: (source: M) => Promise<Group<T>>
  install: (textures: T, level: Level) => void
  fullDiameterPx?: number
  stageMedium?: boolean
  retryPreview?: boolean
  deferUntil?: Promise<void>
  invalidate?: () => void
}) {
  const { maps, install, invalidate, load } = options
  let preview: Group<T> | undefined
  let detail: Group<T> | undefined
  let level: Level = 'preview'
  let wanted: Level = 'preview'
  let disposed = false
  let pending = false
  let timer: ReturnType<typeof setTimeout> | undefined
  let failed: Level | undefined

  function show(group: Group<T>, next: Level) {
    const previous = detail
    try {
      install(group.textures, next)
    } catch (error) {
      if (next !== 'preview') group.release()
      throw error
    }
    level = next
    detail = next === 'preview' ? undefined : group
    previous?.release()
    invalidate?.()
  }

  function schedule() {
    clearTimeout(timer)
    if (disposed || !preview || pending || wanted === level || wanted === failed) return
    // A direct link into the survey must leave a usable globe behind
    // even if the local inset is slow or fails to decode.
    const requested = wanted
    const next =
      requested === 'full' && level === 'preview' && maps.medium && options.stageMedium ? 'medium' : requested
    const relevant = () => !disposed && (wanted === next || wanted === requested)
    const urls = maps[next]!
    timer = setTimeout(async () => {
      pending = true
      try {
        const group = await load(urls)
        if (!relevant()) group.release()
        else show(group, next)
      } catch (error) {
        // Keep the last complete group. Don't start another failing request every frame.
        if (relevant()) {
          failed = wanted
          console.warn('Keeping previous giant maps', urls, error)
        }
      } finally {
        pending = false
        schedule()
      }
    }, 65)
  }

  async function startup() {
    try {
      return await load(maps.preview)
    } catch (error) {
      if (!options.retryPreview || disposed) throw error
      // Retry the complete startup group once after a transient failure.
      return load(maps.preview)
    }
  }
  const ready = (async () => {
    await options.deferUntil
    if (disposed) return
    const group = await startup()
    if (disposed) return group.release()
    preview = group
    show(group, 'preview')
    schedule()
  })()

  return {
    ready,
    level: () => level,
    setView(diameterPx: number, focused: boolean, lowMemory = false) {
      if (disposed) return
      // Hysteresis prevents zooming around a boundary from repeatedly evicting a group.
      const threshold = options.fullDiameterPx ?? 512
      const wantsFull = focused && !lowMemory && diameterPx >= threshold * (wanted === 'full' ? 0.75 : 1)
      const wantsMedium = diameterPx >= (focused ? (wanted === 'preview' ? 100 : 72) : wanted === 'preview' ? 320 : 240)
      const next = maps.full && wantsFull ? 'full' : maps.medium && wantsMedium ? 'medium' : 'preview'
      // A medium request may already be pending when the viewer leaves this body.
      if (preview && detail && (next === 'preview' || (level === 'full' && (lowMemory || !focused))))
        show(preview, 'preview')
      if (wanted === next) return
      wanted = next
      failed = undefined
      schedule()
    },
    dispose() {
      if (disposed) return
      disposed = true
      clearTimeout(timer)
      detail?.release()
      preview?.release()
    },
  }
}
