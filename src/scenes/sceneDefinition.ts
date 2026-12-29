import type { Vector3 } from 'three'
import type { KernelPack } from '@rybosome/tspice'

import type { CameraControllerState, OrbitUp } from '../controls/CameraController.js'
import type { ProceduralSky, SceneBody } from '../scene/SceneModel.js'
import type { BodyRef, FrameId } from '../spice/types.js'

export type ResearchSource = { label: string; url: string }

/** What the observations support, what the model assumes, and what the artist supplied. */
export interface BodyResearch {
  artworkLabel: string
  observations: string
  observationSources: readonly ResearchSource[]
  assumptions: string
  modelSources: readonly ResearchSource[]
  interpretation: string
}

/** An authored renderable body with a stable ID and an optional orbit guide. */
export interface SceneBodyDefinition extends SceneBody {
  id: string
  kind: 'star' | 'planet' | 'moon'
  research?: BodyResearch
  naifIds?: { body: number; barycenter?: number }
  /** Optional east longitude for a north-up equatorial view when focusing this body. */
  focusLongitudeRad?: number
  /** Daylight portrait on focus, measured from the current direction toward the star. */
  daylightPhaseDeg?: number
  /** Angle of projected body north from screen up, positive toward screen right. */
  daylightNorthDeg?: number
  orbitGuide?: { center: BodyRef; spanSec: number; resampleEverySec: number; periodSec?: number }
}

/** Coverage and playback settings for a scene session. */
export interface SceneTimeDefinition {
  minUtc: string
  maxUtc: string
  initialEtSec: number
  quantumSec: number
  stepSec: number
  rateLadder: readonly number[]
  resumeRates: { closeSecPerSec: number; wideSecPerSec: number; maxSecPerSec: number }
}

/** The kernels, bodies, and viewer defaults deployed together as a scene. */
export interface SceneDefinition {
  id: string
  title: string
  kernelPack: KernelPack
  coordinates: { frame: FrameId; observer: BodyRef; observerLabel: string }
  bodies: readonly SceneBodyDefinition[]
  primaryLight: { bodyId: string; color: string; intensity: number }
  time: SceneTimeDefinition
  viewer: {
    /** Axis used to encode the camera angles. Defaults to Sol's +Z. */
    orbitUp?: OrbitUp
    /** Unit normal to the orbital plane for framing a planet with its star. */
    orbitalNorth: Vector3
    sky?: ProceduralSky
    initialFocusId: string
    initialScalePreset?: 'planetary' | 'solar'
    initialOrbitPaths?: boolean
    cameraFovDeg: number
    homePoses: ReadonlyMap<string, CameraControllerState>
    scalePresets: Readonly<
      Record<
        'planetary' | 'solar',
        {
          focusId: string
          planetMultiplier: number
          starMultiplier: number
          /** Default until the user chooses a guide setting or opens a saved view. */
          orbitPaths?: boolean
          cameraPose?: CameraControllerState | ((aspect: number, fovDeg: number) => CameraControllerState)
        }
      >
    >
    radiusLimits: { minRadius: number; maxRadius: number }
    ambientLightIntensity: number
  }
}

const SCENE_ID = /^[a-z0-9]+(?:-[a-z0-9]+)*$/

function isPositive(value: number): boolean {
  return Number.isFinite(value) && value > 0
}

function isNonNegative(value: number): boolean {
  return Number.isFinite(value) && value >= 0
}

/** Check the numeric settings and cross-references of an authored scene. */
export function validateSceneDefinition(scene: SceneDefinition): void {
  const fail = (message: string): never => {
    throw new Error(`Scene "${scene.id}": ${message}`)
  }

  if (!SCENE_ID.test(scene.id)) fail('Invalid scene ID')

  const bodies = new Map<string, SceneBodyDefinition>()
  for (const body of scene.bodies) {
    if (!body.id.trim() || body.id !== body.id.trim() || bodies.has(body.id))
      fail(`Invalid or duplicate body ID "${body.id}"`)
    if (!isPositive(body.style.radiusKm)) fail(`Invalid radius for "${body.id}"`)
    if (body.focusLongitudeRad != null && (!body.bodyFixedFrame || !Number.isFinite(body.focusLongitudeRad))) {
      fail(`Invalid body-fixed focus longitude for "${body.id}"`)
    }
    if (
      body.daylightPhaseDeg != null &&
      (!isPositive(body.daylightPhaseDeg) ||
        body.daylightPhaseDeg >= 90 ||
        body.kind === 'star' ||
        body.focusLongitudeRad != null ||
        scene.viewer.homePoses.has(body.id))
    ) {
      fail(`Invalid daylight focus for "${body.id}"`)
    }
    if (
      body.daylightNorthDeg != null &&
      (body.daylightPhaseDeg == null || !body.bodyFixedFrame || !(Math.abs(body.daylightNorthDeg) < 90))
    ) {
      fail(`Invalid daylight north for "${body.id}"`)
    }
    const { textureLongitudeOffsetRad, emission, figure } = body.style.appearance
    if (
      figure &&
      (!body.bodyFixedFrame ||
        figure.meanRadiusKm !== body.style.radiusKm ||
        !isPositive(figure.polarRadiusKm) ||
        !isPositive(figure.equatorialRadiusKm) ||
        figure.polarRadiusKm > figure.meanRadiusKm ||
        figure.equatorialRadiusKm < figure.meanRadiusKm)
    ) {
      fail(`Invalid oblate figure for "${body.id}"`)
    }
    if (textureLongitudeOffsetRad != null && !Number.isFinite(textureLongitudeOffsetRad)) {
      fail(`Invalid texture longitude offset for "${body.id}"`)
    }
    if (emission && (!emission.color.trim() || !isNonNegative(emission.intensity))) {
      fail(`Invalid surface emission for "${body.id}"`)
    }

    if (
      body.orbitGuide &&
      (!isPositive(body.orbitGuide.spanSec) ||
        !isPositive(body.orbitGuide.resampleEverySec) ||
        (body.orbitGuide.periodSec != null && !isPositive(body.orbitGuide.periodSec)))
    ) {
      fail(`Invalid orbit guide sampling for "${body.id}"`)
    }
    bodies.set(body.id, body)
  }

  if (!bodies.has(scene.viewer.initialFocusId)) fail('Initial focus must name a scene body')
  if (bodies.get(scene.primaryLight.bodyId)?.kind !== 'star') {
    fail('Primary light must name a star in the scene')
  }

  const { primaryLight, viewer, time, kernelPack } = scene
  if (!(Math.abs(viewer.orbitalNorth.lengthSq() - 1) < 1e-6)) fail('Expected a unit orbital pole')
  if (viewer.sky) {
    const { seed, galacticNorth } = viewer.sky
    if (!Number.isSafeInteger(seed)) fail('Invalid sky seed')
    if (galacticNorth && !(Math.abs(galacticNorth.lengthSq() - 1) < 1e-6)) fail('Expected a unit Galactic pole')
  }
  for (const id of viewer.homePoses.keys()) {
    if (!bodies.has(id)) fail(`Unknown home pose body "${id}"`)
  }
  for (const preset of Object.values(viewer.scalePresets)) {
    if (!bodies.has(preset.focusId) || !isPositive(preset.planetMultiplier) || !isPositive(preset.starMultiplier)) {
      fail('Invalid scale preset')
    }
  }
  const { minRadius, maxRadius } = viewer.radiusLimits
  if (!isPositive(minRadius) || !isPositive(maxRadius) || minRadius >= maxRadius) fail('Invalid camera radius limits')
  if (!primaryLight.color.trim() || !isNonNegative(primaryLight.intensity)) fail('Invalid primary light')
  if (!isPositive(viewer.cameraFovDeg) || viewer.cameraFovDeg >= 180 || !isNonNegative(viewer.ambientLightIntensity)) {
    fail('Invalid viewer defaults')
  }

  if (
    !time.minUtc.endsWith('Z') ||
    !time.maxUtc.endsWith('Z') ||
    !(Date.parse(time.minUtc) < Date.parse(time.maxUtc)) ||
    !Number.isFinite(time.initialEtSec) ||
    !isPositive(time.quantumSec) ||
    !isPositive(time.stepSec)
  ) {
    fail('Invalid time bounds or step settings')
  }
  if (
    !time.rateLadder.includes(0) ||
    time.rateLadder.some((rate, index, rates) => !Number.isFinite(rate) || (index > 0 && rate <= rates[index - 1]))
  ) {
    fail('Playback rates must be finite, increasing, and include zero')
  }
  const { closeSecPerSec, wideSecPerSec, maxSecPerSec } = time.resumeRates
  if (
    !isPositive(closeSecPerSec) ||
    !isPositive(wideSecPerSec) ||
    !isPositive(maxSecPerSec) ||
    maxSecPerSec < Math.max(closeSecPerSec, wideSecPerSec)
  ) {
    fail('Invalid playback resume rates')
  }

  if (kernelPack.kernels.length === 0 || (kernelPack.baseUrl != null && !kernelPack.baseUrl.endsWith('/'))) {
    fail('Kernel pack requires entries and a directory-style base URL')
  }
  const kernelPaths = new Set<string>()
  for (const kernel of kernelPack.kernels) {
    if (!kernel.path.trim() || !kernel.url.trim() || kernelPaths.has(kernel.path)) {
      fail(`Invalid or duplicate kernel path "${kernel.path}"`)
    }
    kernelPaths.add(kernel.path)
  }
}
