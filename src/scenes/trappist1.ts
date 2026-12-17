import { kernels } from '@rybosome/tspice'
import { MathUtils, Vector3 } from 'three'

import { DEFAULT_RESUME_RATE_HOUR_SEC_PER_SEC } from '../time/defaultPlaybackRate.js'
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

// Both source atlases center the approved view on 90°W. Move that meridian
// into daylight in the synchronous body frame, with the star on the right.
function rockySurface(planet: Planet, focusLongitudeDeg: number, color: string, normalScale: number) {
  const focusLongitudeRad = MathUtils.degToRad(focusLongitudeDeg)
  const prefix = `static/textures/planets/trappist-1${planet}`
  const appearance: BodyAppearanceStyle = {
    textureLongitudeOffsetRad: Math.PI / 2 + focusLongitudeRad,
    surface: {
      color,
      highDetail: true,
      texture: { url: `${prefix}-albedo-4k.jpg`, color: '#ffffff' },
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

const solid = (color: string): BodyAppearanceStyle => ({ surface: { color, roughness: 1 } })

// Agol et al. (2021), Table 6, R [10^8 cm] converted directly to km.
const planets: Record<Planet, { radiusKm: number; appearance: BodyAppearanceStyle; focusLongitudeRad?: number }> = {
  b: { radiusKm: 7119, ...rockySurface('b', -53, '#795644', 1.7) }, // The Drowned Ring
  c: { radiusKm: 6995, ...rockySurface('c', -39, '#d3aa82', 1.75) }, // The Crossing
  d: { radiusKm: 5026, appearance: solid('#a89991') },
  e: { radiusKm: 5868, appearance: solid('#96aba6') },
  f: { radiusKm: 6664, appearance: solid('#bbad99') },
  g: { radiusKm: 7204, appearance: solid('#9cabb7') },
  h: { radiusKm: 4817, appearance: solid('#c6cdd6') },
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

// +Z points back to Earth, reversing the sign of TRAPPIST-1's Galactic latitude.
// https://exoplanetarchive.ipac.caltech.edu/overview/TRAPPIST-1
const earthLatitude = MathUtils.degToRad(56.64891)
// The kernel leaves sky roll free. Measure from orbital north (+Y) toward +X.
const skyRoll = MathUtils.degToRad(40)
const galacticNorth = new Vector3(
  Math.cos(earthLatitude) * Math.sin(skyRoll),
  Math.cos(earthLatitude) * Math.cos(skyRoll),
  Math.sin(earthLatitude),
)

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
  primaryLight: { bodyId: host.modelBody, color: '#ffd0ad', intensity: 2.1 },
  time: {
    minUtc: model.playback.start_utc,
    maxUtc: model.playback.end_utc,
    initialEtSec: (midpoint - (model.time.j2000_jd - model.time.jd_offset)) * day,
    quantumSec: 0.1,
    stepSec: 60,
    rateLadder: [-day, -21600, -3600, -600, -60, -1, 0, 1, 60, 600, 3600, 21600, day],
    resumeRates: { closeSecPerSec: 60, wideSecPerSec: DEFAULT_RESUME_RATE_HOUR_SEC_PER_SEC, maxSecPerSec: day },
  },
  viewer: {
    orbitUp: 'y',
    sky: { seed: 230630, galacticNorth },
    initialFocusId: 'b',
    initialScalePreset: 'planetary',
    initialOrbitPaths: false,
    cameraFovDeg: 50,
    overviewSpanKm: 30_000_000,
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
