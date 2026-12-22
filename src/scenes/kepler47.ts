import { kernels } from '@rybosome/tspice'
import { Vector2, Vector3 } from 'three'

import { galacticNorth, kepler } from '../atlas/systems.js'
import model from '../../custom-kernels/kepler-47/model/model.json'
import pack from '../../custom-kernels/kepler-47/pack.json'
import type { CameraControllerState } from '../controls/CameraController.js'
import { CAMERA_LIMITS } from '../controls/physicalScale.js'
import type { SceneBodyDefinition, SceneDefinition } from './sceneDefinition.js'

const day = model.time.seconds_per_day
const [lsk, ...systemKernels] = pack.kernels
const [primary] = pack.bodies
const colors = { A: '#ffe1ac', B: '#ff9447', b: '#58c9ca', d: '#62758d', c: '#a997ff' }
type Body = keyof typeof colors

const orbitalNorth = new Vector3(0, -0.99997721, 0.00675069).normalize()
const initialEtSec = 358516866.2 // 2011-05-13 00:00 UTC, separated suns seen from b.

// The pole, rotation periods and prime meridians are illustrative. Project each
// daylight eye onto the common equator at arrival. Palette vectors are linear.
function clouds(id: Body, radiusKm: number) {
  if (id === 'A' || id === 'B') return
  const common = { prefix: `static/textures/planets/kepler-47${id}-`, north: orbitalNorth, epoch: initialEtSec }
  switch (id) {
    case 'b':
      return {
        ...common,
        gap: 50 / radiusKm,
        period: 16 * 3600,
        meridian: new Vector3(-0.23781427599473937, -0.024450925884387607, -2.9841159839018156),
      }
    case 'd':
      return {
        ...common,
        gap: 90 / radiusKm,
        period: 20 * 3600,
        meridian: new Vector3(2.56851587557019, -0.023631559506058098, 1.5376181025732667),
        relief: {
          center: new Vector2(194 / 360, 76 / 180),
          rise: 65 / radiusKm,
          base: new Vector3(1, 0.823, 0.637),
          crest: new Vector3(1, 0.635, 0.367),
        },
      }
    case 'c':
      return {
        ...common,
        gap: 65 / radiusKm,
        period: 18 * 3600,
        meridian: new Vector3(2.612043403285415, -0.02215364889482737, 1.4624774043436),
        relief: {
          center: new Vector2(192 / 360, 110 / 180),
          rise: 45 / radiusKm,
          base: new Vector3(0.59, 0.668, 1),
          crest: new Vector3(0.815, 0.867, 1),
        },
      }
  }
}

const bodies = pack.bodies.map(({ modelBody, sceneId, name, guideDays }): SceneBodyDefinition => {
  if (!Object.hasOwn(colors, modelBody)) throw new Error(`Unknown Kepler-47 body ${modelBody}`)
  const id = modelBody as Body
  const color = colors[id]
  const star = id === 'A' || id === 'B'
  const radiusKm = model.radii[id] * (star ? model.radii.solar_km : model.radii.earth_km)
  const spanSec = guideDays * day
  return {
    id: sceneId,
    body: name,
    kind: star ? 'star' : 'planet',
    daylightPhaseDeg: id === 'd' || id === 'c' ? 45 : undefined,
    // Open barycentric paths. No fixed period or body-fixed attitude is implied.
    orbitGuide: { center: pack.barycenter.name, spanSec, resampleEverySec: spanSec / 12 },
    style: {
      label: `Kepler-47 ${id}`,
      radiusKm,
      appearance: {
        surface: { color, roughness: 1 },
        veil: clouds(id, radiusKm),
        emission: star ? { color, intensity: id === 'A' ? 3.5 : 4, bloom: true } : undefined,
      },
    },
  }
})

const binary: CameraControllerState = {
  target: new Vector3(),
  radius: 88,
  yaw: 2.25,
  pitch: -0.98,
  lookYaw: 0,
  lookPitch: 0,
  lookRoll: 0,
}

// Fit the projected orbital disk, including the displacement of A from the
// barycenter. In millions of km the sampled envelope is 150.53 + 3.31 in
// the orbital plane and 3.36 + 0.03 out of plane, before enlarging c.
function overview(aspect: number, fovDeg: number): CameraControllerState {
  const portrait = aspect < 1
  const field = Math.tan((fovDeg * Math.PI) / 360)
  const long = field * Math.max(aspect, 1) * 0.82
  const short = field * Math.min(aspect, 1) * 0.82
  const elevation = (Math.min(44, 60 * Math.min(aspect, 1 / aspect)) * Math.PI) / 180
  const sin = Math.sin(elevation),
    cos = Math.cos(elevation)
  const radius = 158,
    height = 7

  // Support of the bounding cylinder against the two short frustum planes.
  // Aim between their limits to compensate for the larger near arc.
  const near = radius * (sin + short * cos) + height * Math.abs(cos - short * sin)
  const far = radius * Math.abs(sin - short * cos) + height * (cos + short * sin)
  const offset = (near - far) / 2
  const depth = Math.max((near + far) / (2 * short), radius * Math.hypot(1 / long, cos) + height * sin)
  const aim = Math.atan2(offset, depth)
  return {
    ...binary,
    radius: Math.hypot(depth, offset),
    yaw: ((portrait ? -155 : -121) * Math.PI) / 180,
    pitch: aim - elevation,
    lookPitch: aim,
    lookRoll: portrait ? Math.PI / 2 : Math.PI,
  }
}

/** Five interacting bodies in the local timing-fit frame of Orosz et al. (2019). */
export const KEPLER47_SCENE = {
  id: 'kepler-47',
  title: 'Kepler-47',
  kernelPack: kernels.custom({ origin: 'static/kernels/', pathBase: '' }).pick(lsk, ...systemKernels),
  coordinates: { frame: pack.frame.name, observer: pack.barycenter.name, observerLabel: 'center of mass' },
  bodies,
  // A supplies the directional illumination. B is ~0.5% as bright in the optical (§2.2).
  primaryLight: { bodyId: primary.sceneId, color: '#fff1db', intensity: 2.5 },
  time: {
    minUtc: model.playback.start_utc,
    maxUtc: model.playback.end_utc,
    initialEtSec,
    quantumSec: 0.1,
    stepSec: 60,
    rateLadder: [-day, -21600, -3600, -600, -60, -1, 0, 1, 60, 600, 3600, 21600, day],
    resumeRates: { closeSecPerSec: 60, wideSecPerSec: 3600, maxSecPerSec: day },
  },
  viewer: {
    orbitUp: 'y',
    sky: { seed: 47019, galacticNorth: galacticNorth(kepler) },
    initialFocusId: 'planet-b',
    initialScalePreset: 'planetary',
    initialOrbitPaths: false,
    cameraFovDeg: 50,
    homePoses: new Map([[primary.sceneId, binary]]),
    scalePresets: {
      planetary: { focusId: 'planet-b', planetMultiplier: 1, starMultiplier: 1, orbitPaths: false },
      solar: {
        focusId: primary.sceneId,
        planetMultiplier: 100,
        starMultiplier: 5,
        cameraPose: overview,
        orbitPaths: true,
      },
    },
    orbitalNorth,
    radiusLimits: CAMERA_LIMITS,
    ambientLightIntensity: 0.12,
  },
} satisfies SceneDefinition
