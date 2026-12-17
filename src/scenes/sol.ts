import { Vector3 } from 'three'
import { kernels } from '@rybosome/tspice'

import { CAMERA_LIMITS } from '../controls/physicalScale.js'
import { J2000_FRAME } from '../spice/types.js'
import {
  DEFAULT_RESUME_RATE_DAY_SEC_PER_SEC,
  DEFAULT_RESUME_RATE_HOUR_SEC_PER_SEC,
  DEFAULT_RESUME_RATE_WEEK_SEC_PER_SEC,
} from '../time/defaultPlaybackRate.js'
import type { SceneDefinition } from './sceneDefinition.js'
import { SOL_BODIES } from './solBodies.js'
import { SOL_HOME_POSES } from './solHomePresets.js'
import { SOLAR_SCALE_CAMERA_STATE } from './solScalePresets.js'

// Mean J2000 obliquity, matching the ECLIPJ2000 plane in the J2000 frame.
const obliquity = (84_381.448 / 3600) * (Math.PI / 180)

/**
 * Rate ladder (simulation seconds per wall-clock second).
 * Includes both forward and reverse rates for easy cycling.
 * Values are sorted from slowest reverse to fastest forward.
 */
export const RATE_LADDER = [
  -86400 * 365, // -1 year/s (reverse)
  -86400 * 30, // -1 month/s (reverse)
  -86400 * 7, // -1 week/s (reverse)
  -86400, // -1 day/s (reverse)
  -3600, // -1 hour/s (reverse)
  -60, // -1 minute/s (reverse)
  -1, // -1x (reverse real-time)
  0, // Paused
  1, // 1x (real-time)
  60, // 1 minute/s
  3600, // 1 hour/s
  86400, // 1 day/s
  86400 * 7, // 1 week/s
  86400 * 30, // 1 month/s
  86400 * 365, // 1 year/s
] as const

/** The Solar System package shipped by the viewer. */
export const SOL_SCENE = {
  id: 'sol',
  title: 'Sol',
  kernelPack: kernels
    .custom({ origin: 'static/kernels/naif/', pathBase: 'naif/' })
    .pick(['lsk/naif0012.tls', 'pck/pck00011.tpc', 'spk/planets/de432s.bsp']),
  coordinates: { frame: J2000_FRAME, observer: 'SUN', observerLabel: 'Sun' },
  bodies: SOL_BODIES,
  primaryLight: { bodyId: 'SUN', color: '#ffffff', intensity: 2.1 },
  time: {
    minUtc: '1950-01-01T00:00:00Z',
    maxUtc: '2050-01-01T23:58:00Z', // The SPK ends at Jan 2 00:00:00 TDB; UTC trails TDB by about 69 s.
    initialEtSec: 0,
    quantumSec: 0.1,
    stepSec: 60,
    rateLadder: RATE_LADDER,
    resumeRates: {
      closeSecPerSec: DEFAULT_RESUME_RATE_HOUR_SEC_PER_SEC,
      wideSecPerSec: DEFAULT_RESUME_RATE_DAY_SEC_PER_SEC,
      maxSecPerSec: DEFAULT_RESUME_RATE_WEEK_SEC_PER_SEC,
    },
  },
  viewer: {
    initialFocusId: 'EARTH',
    cameraFovDeg: 50,
    overviewSpanKm: 300_000_000,
    homePoses: SOL_HOME_POSES,
    scalePresets: {
      planetary: { focusId: 'EARTH', planetMultiplier: 1, starMultiplier: 1 },
      solar: { focusId: 'SUN', planetMultiplier: 800, starMultiplier: 12, cameraPose: SOLAR_SCALE_CAMERA_STATE },
    },
    orbitalNorth: new Vector3(0, -Math.sin(obliquity), Math.cos(obliquity)),
    radiusLimits: CAMERA_LIMITS,
    ambientLightIntensity: 0.45,
  },
} satisfies SceneDefinition
