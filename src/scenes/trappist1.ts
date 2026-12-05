import { kernels } from '@rybosome/tspice'
import { Vector3 } from 'three'

import model from '../../custom-kernels/trappist-1/model/model.json'
import pack from '../../custom-kernels/trappist-1/pack.json'
import type { CameraControllerState } from '../controls/CameraController.js'
import type { SceneBodyDefinition, SceneDefinition } from './sceneDefinition.js'

const day = model.time.seconds_per_day
const periods = model.spin.period_days
type Planet = keyof typeof periods

// Agol et al. (2021), Table 6, R [10^8 cm] converted directly to km.
// Colors distinguish the planets in this first scene and are illustrative.
const planets = {
  b: { radiusKm: 7119, color: '#c58b70' },
  c: { radiusKm: 6995, color: '#d3aa82' },
  d: { radiusKm: 5026, color: '#a89991' },
  e: { radiusKm: 5868, color: '#96aba6' },
  f: { radiusKm: 6664, color: '#bbad99' },
  g: { radiusKm: 7204, color: '#9cabb7' },
  h: { radiusKm: 4817, color: '#c6cdd6' },
} satisfies Record<Planet, { radiusKm: number; color: string }>

const [clockKernel, ...systemKernels] = pack.kernels
const [host, ...companions] = pack.bodies
const bodies: SceneBodyDefinition[] = [
  {
    id: host.modelBody,
    body: host.name,
    kind: 'star',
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
    const { radiusKm, color } = planets[key as Planet]
    const periodSec = periods[key as Planet] * day
    return {
      id: key,
      body: body.name,
      kind: 'planet',
      bodyFixedFrame: body.fixedFrame,
      orbitGuide: { center: host.name, periodSec, spanSec: periodSec, resampleEverySec: periodSec / 12 },
      style: { label: `TRAPPIST-1 ${key}`, radiusKm, appearance: { surface: { color, roughness: 1 } } },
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
const closeup: CameraControllerState = { ...overview, radius: 0.035 }
const midpoint = (model.playback.start_minus_offset_days + model.playback.end_minus_offset_days) / 2

/** Historical eight-body scene backed by the TRAPPIST-1 v1 kernel release. */
export const TRAPPIST1_SCENE = {
  id: 'trappist-1',
  title: 'TRAPPIST-1',
  kernelPack: kernels.custom({ origin: 'static/kernels/', pathBase: '' }).pick(clockKernel, ...systemKernels),
  coordinates: { frame: pack.frame.name, observer: pack.barycenter.name },
  bodies,
  primaryLight: { bodyId: host.modelBody, color: '#ffefe0', intensity: 2.1 },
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
    initialFocusId: host.modelBody,
    initialScalePreset: 'solar',
    initialOrbitPaths: true,
    cameraFovDeg: 50,
    homePoses: new Map([[host.modelBody, overview]]),
    scalePresets: {
      planetary: { focusId: 'e', planetMultiplier: 1, starMultiplier: 1, cameraPose: closeup },
      solar: { focusId: host.modelBody, planetMultiplier: 10 ** 1.5, starMultiplier: 5, cameraPose: overview },
    },
    radiusLimits: { minRadius: 0.006, maxRadius: 180 },
    ambientLightIntensity: 0.42,
  },
} satisfies SceneDefinition
