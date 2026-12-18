import * as THREE from 'three'
import { loadTextureCached } from './loadTextureCached.js'

const globalFields = {
  wetAlbedo: 'albedo.jpg',
  wetNormal: 'normal.jpg',
  wetRough: 'roughness.png',
  wetWater: 'water.png',
  lowField: 'low.png',
  highField: 'high.png',
  lowSlope: 'low-normal.jpg',
  highSlope: 'high-normal.jpg',
}
const surveyFields = {
  straitAlbedo: 'strait-albedo.jpg',
  straitNormal: 'strait-normal.jpg',
  straitWater: 'strait-water.png',
  straitHigh: 'strait-high.png',
  straitSlope: 'strait-high-normal.jpg',
  straitLow: 'strait-low.png',
}
type Stage = 'preview' | 'global' | 'survey'
type Group = Awaited<ReturnType<typeof loadGroup>>

// Preview and global groups address the same uniforms. A survey supplements the globe.
async function loadGroup(prefix: string, stage: Stage, mips: Record<string, string>) {
  const fields = stage === 'survey' ? surveyFields : globalFields
  const results = await Promise.allSettled(
    Object.entries(fields).map(async ([name, file]) => {
      const url = stage === 'preview' ? mips[prefix + file] : prefix + file
      if (!url) throw new Error('Missing preview for ' + file)
      const handle = await loadTextureCached(url, {
        colorSpace: file.endsWith('albedo.jpg') ? THREE.SRGBColorSpace : THREE.NoColorSpace,
        highDetail: true,
      })
      return { name, handle }
    }),
  )
  const loaded = results.flatMap((r) => (r.status === 'fulfilled' ? [r.value] : []))
  const release = () => loaded.forEach(({ handle }) => handle.release())
  const failure = results.find((r) => r.status === 'rejected')
  if (failure) {
    release()
    throw failure.reason
  }
  const local = stage === 'survey'
  const wrap = local ? THREE.ClampToEdgeWrapping : THREE.RepeatWrapping
  for (const { handle } of loaded) {
    const { texture } = handle
    if (!texture.image?.width || texture.image.width !== texture.image.height * (local ? 1 : 2)) {
      release()
      throw new Error('Unexpected ' + stage + ' map dimensions for ' + prefix)
    }
    if (texture.wrapS !== wrap || texture.wrapT !== THREE.ClampToEdgeWrapping || texture.anisotropy !== 4) {
      texture.wrapS = wrap
      texture.wrapT = THREE.ClampToEdgeWrapping
      texture.anisotropy = 4
      texture.needsUpdate = true
    }
  }
  return { loaded, release }
}

/** Keep preview, full globe and survey independent. Publish a group only when every sampler is ready. */
export function createWetMaps(options: {
  prefix: string
  adaptive: boolean
  deferUntil?: Promise<void>
  mips?: Record<string, string>
  invalidate?: () => void
}) {
  const { prefix, adaptive, invalidate, mips = import.meta.env.ORRERY_MIPS ?? {} } = options
  const samplers = Object.fromEntries(
    Object.keys({ ...globalFields, ...surveyFields }).map((key) => [
      key,
      new THREE.Uniform<THREE.Texture | null>(null),
    ]),
  )
  const wetLevel = new THREE.Uniform(0)
  const wetInset = new THREE.Uniform(0)
  let preview: Group | undefined
  let globe: Group | undefined
  let survey: Group | undefined
  let disposed = false
  let started = false
  let wantsGlobe = !adaptive
  let wantsSurvey = !adaptive
  let pending = false
  let timer: ReturnType<typeof setTimeout> | undefined
  let failed: Stage | undefined

  function bind(group: Group | undefined, local: boolean) {
    for (const key of Object.keys(local ? surveyFields : globalFields)) samplers[key].value = null
    for (const { name, handle } of group?.loaded ?? []) samplers[name].value = handle.texture
    if (local) wetInset.value = group?.loaded.length ?? 0
    else wetLevel.value = group ? (group === preview ? 1 : 2) : 0
    invalidate?.()
  }

  function nextStage() {
    if (!wantsGlobe) return
    if (!globe) return 'global'
    if (wantsSurvey && !survey) return 'survey'
  }
  function schedule() {
    clearTimeout(timer)
    const next = nextStage()
    if (!adaptive || !started || disposed || pending || !next || failed === next) return
    timer = setTimeout(() => void request(next), next === 'global' ? 80 : 120)
  }
  async function request(stage: Stage) {
    pending = true
    try {
      const group = await loadGroup(prefix, stage, mips)
      if (disposed || (stage !== 'preview' && nextStage() !== stage)) {
        group.release()
        return
      }
      if (stage === 'preview') preview = group
      else if (stage === 'global') globe = group
      else survey = group
      bind(group, stage === 'survey')
    } catch (error) {
      if (!disposed && (stage === 'preview' || stage === nextStage())) {
        failed = stage
        console.warn('Could not load ' + stage + ' texture group for ' + prefix, error)
      }
    } finally {
      pending = false
      schedule()
    }
  }
  const ready = (async () => {
    await options.deferUntil
    if (disposed) return
    started = true
    if (adaptive) return request('preview')
    // A standalone material viewer needs the complete survey without focus events.
    await request('global')
    if (globe && !disposed) await request('survey')
  })()

  const detail = {
    ready,
    level: (): 'preview' | 'full' => (globe ? 'full' : 'preview'),
    setView(diameterPx: number, focused: boolean, lowMemory = false) {
      if (!adaptive || disposed) return
      const full = focused && !lowMemory && diameterPx >= (wantsGlobe ? 88 : 128)
      const close = full && diameterPx >= (wantsSurvey ? 960 : 1230)
      if (wantsGlobe === full && wantsSurvey === close) return
      wantsGlobe = full
      wantsSurvey = close
      if (!close && survey) {
        bind(undefined, true)
        survey.release()
        survey = undefined
      }
      if (!full && globe) {
        bind(preview, false)
        globe.release()
        globe = undefined
      }
      if (failed !== nextStage()) failed = undefined
      schedule()
    },
    dispose() {
      if (disposed) return
      disposed = true
      clearTimeout(timer)
      survey?.release()
      globe?.release()
      preview?.release()
      for (const sampler of Object.values(samplers)) sampler.value = null
    },
  }
  return { detail, samplers, wetLevel, wetInset }
}
