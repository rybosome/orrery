import { kernels } from '@rybosome/tspice'
import { MathUtils, Vector3 } from 'three'

import { galacticNorth, trappist } from '../atlas/systems.js'
import { CAMERA_LIMITS } from '../controls/physicalScale.js'
import model from '../../custom-kernels/trappist-1/model/model.json'
import pack from '../../custom-kernels/trappist-1/pack.json'
import type { CameraControllerState } from '../controls/CameraController.js'
import type { BodyAppearanceStyle } from '../scene/SceneModel.js'
import type { SceneBodyDefinition, SceneDefinition } from './sceneDefinition.js'
import { trappistResearch } from './trappist1Research.js'

const day = model.time.seconds_per_day
const periods = model.spin.period_days
type Planet = keyof typeof periods

// The source atlases center the approved view on 90°W. Move that meridian
// into daylight in the synchronous body frame, with the star on the right.
function rockySurface(
  planet: 'b' | 'c' | 'd',
  focusLongitudeDeg: number,
  color: string,
  normalScale: number,
  tint = '#ffffff',
) {
  const focusLongitudeRad = MathUtils.degToRad(focusLongitudeDeg)
  const prefix = `static/textures/planets/trappist-1${planet}`
  const appearance: BodyAppearanceStyle = {
    textureLongitudeOffsetRad: Math.PI / 2 + focusLongitudeRad,
    surface: {
      color,
      highDetail: true,
      texture: { url: `${prefix}-albedo-4k.jpg`, color: tint },
      normalTexture: { url: `${prefix}-normal-4k.jpg` },
      normalScale,
      roughnessTexture: { url: `${prefix}-roughness-4k.png` },
      roughness: 1,
      nightAlbedo: 0.04,
      terminatorTwilight: 0.12,
    },
  }
  return { appearance, focusLongitudeRad }
}

// The ice worlds use physical east longitudes and smaller material maps.
function glacialSurface(planet: 'f' | 'g', focusLongitudeDeg: number, color: string, tint: string) {
  const prefix = `static/textures/planets/trappist-1${planet}`
  const appearance: BodyAppearanceStyle = {
    surface: {
      color,
      highDetail: true,
      texture: { url: `${prefix}-albedo-4k.jpg`, color: tint },
      normalTexture: { url: `${prefix}-normal-2k.jpg` },
      normalScale: 2,
      roughnessTexture: { url: `${prefix}-roughness-2k.png` },
      roughness: 1,
      nightAlbedo: 0.04,
      terminatorTwilight: 0.19,
      twilightBelowHorizon: 0.12,
    },
  }
  return { appearance, focusLongitudeRad: MathUtils.degToRad(focusLongitudeDeg) }
}

const starlight = { color: '#ffd0ad', intensity: 2.1 }
const breakwaterRadiusKm = 5868

// Agol et al. (2021), Table 6, R [10^8 cm] converted directly to km.
const planets: Record<Planet, { radiusKm: number; appearance: BodyAppearanceStyle; focusLongitudeRad: number }> = {
  b: { radiusKm: 7119, ...rockySurface('b', -53, '#795644', 1.7) }, // The Drowned Ring
  c: { radiusKm: 6995, ...rockySurface('c', -39, '#d3aa82', 1.75) }, // The Crossing
  d: { radiusKm: 5026, ...rockySurface('d', -46.124, '#566575', 1.6, '#c6e2ff') }, // The Cleft
  // The Breakwater uses physical east longitude throughout. The star starts 0.483092° east.
  e: {
    radiusKm: breakwaterRadiusKm,
    focusLongitudeRad: MathUtils.degToRad(-51.516908),
    appearance: {
      surface: { color: '#677586', roughness: 1, highDetail: true },
      wet: {
        prefix: 'static/textures/planets/trappist-1e-',
        ...starlight,
        radiusKm: breakwaterRadiusKm,
        sunDiameterDeg: 2.15912,
        tint: [1, 1.54, 2.32],
      },
    },
  },
  // The Offset starts with the star 0.145916° west, The Comb with it 1.089680° east.
  f: { radiusKm: 6664, ...glacialSurface('f', -52.145916, '#a4b5c8', '#badbff') },
  g: { radiusKm: 7204, ...glacialSurface('g', -50.91032, '#9cabb7', '#c6e5ff') },
  // The Missing Rim uses physical east longitudes. The star starts 0.32373589° west.
  h: {
    radiusKm: 4817,
    focusLongitudeRad: MathUtils.degToRad(-52.32373589),
    appearance: {
      surface: {
        color: '#c6cdd6',
        highDetail: true,
        texture: { url: 'static/textures/planets/trappist-1h-albedo-4k.jpg', color: '#cee5ff' },
        normalTexture: { url: 'static/textures/planets/trappist-1h-normal-2k.jpg' },
        normalScale: 1.75,
        roughnessTexture: { url: 'static/textures/planets/trappist-1h-roughness-2k.jpg' },
        roughness: 1,
        nightAlbedo: 0.04,
        terminatorTwilight: 0.1,
        twilightBelowHorizon: 0.015,
      },
    },
  },
}

const [clockKernel, ...systemKernels] = pack.kernels
const [host, ...companions] = pack.bodies
const bodies: SceneBodyDefinition[] = [
  {
    id: host.modelBody,
    body: host.name,
    kind: 'star',
    research: trappistResearch.star,
    style: {
      label: host.name,
      radiusKm: 0.1192 * 695_700, // Agol Table 7, in nominal solar radii.
      appearance: {
        surface: { color: '#ed985e', roughness: 1 },
        emission: { color: '#ffab76', intensity: 3, bloom: true },
      },
    },
  },
  ...companions.map((body): SceneBodyDefinition => {
    const key = body.modelBody
    if (!Object.hasOwn(planets, key) || !body.fixedFrame) throw new Error(`Incomplete TRAPPIST-1 planet: ${key}`)
    const { radiusKm, appearance, focusLongitudeRad } = planets[key as Planet]
    const periodSec = periods[key as Planet] * day
    return {
      id: key,
      body: body.name,
      kind: 'planet',
      research: trappistResearch[key as Planet],
      bodyFixedFrame: body.fixedFrame,
      focusLongitudeRad,
      orbitGuide: { center: host.name, periodSec, spanSec: periodSec, resampleEverySec: periodSec / 12 },
      style: { label: `TRAPPIST-1 ${key}`, radiusKm, appearance },
    }
  }),
]

const overview: CameraControllerState = {
  target: new Vector3(),
  radius: 26,
  yaw: 0.55,
  pitch: 0.18,
  lookYaw: 0,
  lookPitch: 0,
  lookRoll: 0,
}
const midpoint = (model.playback.start_minus_offset_days + model.playback.end_minus_offset_days) / 2

/** Historical eight-body scene backed by the TRAPPIST-1 v1 kernel release. */
export const TRAPPIST1_SCENE = {
  id: 'trappist-1',
  title: 'TRAPPIST-1',
  kernelPack: kernels.custom({ origin: 'static/kernels/', pathBase: '' }).pick(clockKernel, ...systemKernels),
  coordinates: { frame: pack.frame.name, observer: pack.barycenter.name, observerLabel: 'center of mass' },
  bodies,
  primaryLight: { bodyId: host.modelBody, ...starlight },
  time: {
    minUtc: model.playback.start_utc,
    maxUtc: model.playback.end_utc,
    initialEtSec: (midpoint - (model.time.j2000_jd - model.time.jd_offset)) * day,
    quantumSec: 0.1,
    stepSec: 60,
    rateLadder: [-day, -21600, -3600, -600, -60, -1, 0, 1, 60, 600, 3600, 21600, day],
    resumeRates: { closeSecPerSec: 60, wideSecPerSec: 3600, maxSecPerSec: day },
  },
  viewer: {
    orbitUp: 'y',
    sky: { seed: 230630, galacticNorth: galacticNorth(trappist) },
    initialFocusId: 'b',
    initialScalePreset: 'planetary',
    initialOrbitPaths: false,
    cameraFovDeg: 50,
    homePoses: new Map([[host.modelBody, overview]]),
    scalePresets: {
      planetary: { focusId: 'b', planetMultiplier: 1, starMultiplier: 1 },
      solar: { focusId: host.modelBody, planetMultiplier: 10 ** 1.5, starMultiplier: 5, cameraPose: overview },
    },
    orbitalNorth: new Vector3(0, 1, 0),
    radiusLimits: CAMERA_LIMITS,
    ambientLightIntensity: 0.42,
  },
} satisfies SceneDefinition
