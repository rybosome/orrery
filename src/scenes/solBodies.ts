import type { SceneBodyDefinition } from './sceneDefinition.js'

import { venusMaps, venusResearch } from './venus.js'
import { saturnClouds, saturnResearch } from './saturn.js'
import { jupiterClouds, jupiterResearch } from './jupiter.js'
import { uranusResearch } from './uranus.js'

const DAY_SEC = 86_400

// Approximate fill for legacy cloud maps. The full scattering material owns its light response.
const giantTwilight = { nightAlbedo: 0.008, twilightBelowHorizon: 0.04, terminatorTwilight: 0.14 }

function orbitGuide(periodDays: number, center = 'SUN'): NonNullable<SceneBodyDefinition['orbitGuide']> {
  const periodSec = periodDays * DAY_SEC
  return {
    center,
    periodSec,
    spanSec: Math.min(periodSec, 50 * 365.25 * DAY_SEC),
    resampleEverySec: center === 'EARTH' ? 3_600 : DAY_SEC,
  }
}

export const SOL_BODIES: readonly SceneBodyDefinition[] = [
  {
    id: 'SUN',
    body: 'SUN',
    naifIds: { body: 10 },
    kind: 'star',
    style: {
      radiusKm: 695_700,
      appearance: {
        emission: { color: '#ffcc55', intensity: 10, bloom: true },
        surface: {
          color: '#ffb703',
          roughness: 0.2,
          texture: {
            url: 'static/textures/planets/sun.png',
            kind: 'sun',
            color: '#ffb703',
          },
        },
      },
      label: 'Sun',
    },
  },
  {
    id: 'MERCURY',
    orbitGuide: orbitGuide(87.969),
    // NOTE: de432s has barycenters for most planets (not the planet body IDs).
    body: 1,
    naifIds: { body: 199, barycenter: 1 },
    kind: 'planet',
    bodyFixedFrame: 'IAU_MERCURY',
    style: {
      radiusKm: 2_439.7,
      appearance: {
        surface: {
          color: '#9ca3af',
          // Mercury: rough, rocky, and airless.
          roughness: 0.98,
          metalness: 0.0,
          bumpScale: 0.035,
          // Suppress ambient-lit washout on the night side.
          nightAlbedo: 0.02,
          terminatorTwilight: 0.06,
          texture: {
            url: 'static/textures/planets/mercury.jpg',
            // Avoid unintentionally tinting/darkening the albedo texture.
            color: '#ffffff',
          },
        },
      },
      label: 'Mercury',
    },
  },
  {
    id: 'VENUS',
    orbitGuide: orbitGuide(224.701),
    body: 2,
    naifIds: { body: 299, barycenter: 2 },
    kind: 'planet',
    bodyFixedFrame: 'IAU_VENUS',
    daylightPhaseDeg: 40,
    daylightNorthDeg: -21,
    research: venusResearch,
    style: {
      radiusKm: 6_051.8,
      appearance: {
        surface: { color: '#fcf9ed', highDetail: true },
        venus: venusMaps,
      },
      label: 'Venus',
    },
  },
  {
    id: 'EARTH',
    orbitGuide: orbitGuide(365.256),
    body: 'EARTH',
    naifIds: { body: 399, barycenter: 3 },
    kind: 'planet',
    bodyFixedFrame: 'IAU_EARTH',
    style: {
      radiusKm: 6_371,
      appearance: {
        surface: {
          color: '#2a9d8f',
          nightAlbedo: 0.004,
          terminatorTwilight: 0.12,
          texture: {
            url: 'static/textures/planets/earth.png',
            color: '#e6e6e6',
          },
        },
        nightLights: {
          textureUrl: 'static/textures/planets/earth-nightlights.jpg',
          intensity: 1.35,
          twilight: 0.12,
        },
        clouds: {
          textureUrl: 'static/textures/planets/earth-clouds.jpg',
          radiusRatio: 1.01,
          opacity: 0.85,
          alphaTest: 0.02,
          driftRadPerSec: 0.00004,
          nightMultiplier: 0,
          twilight: 0.12,
        },
        water: { blueAlbedoFallback: true, roughness: 0.06, specularIntensity: 0.35 },
        layers: [
          {
            kind: 'atmosphere',
            atmosphere: {
              radiusRatio: 1.015,
              renderOrder: 2,
              color: '#79b8ff',
              intensity: 0.55,
              rimPower: 2.2,
              sunBias: 0.65,
            },
          },
        ],
      },
      label: 'Earth',
    },
  },
  {
    id: 'MARS',
    orbitGuide: orbitGuide(686.98),
    body: 4,
    naifIds: { body: 499, barycenter: 4 },
    kind: 'planet',
    bodyFixedFrame: 'IAU_MARS',
    style: {
      radiusKm: 3_389.5,
      appearance: {
        surface: {
          color: '#e76f51',
          // Keep Mars quite rough so the Viking mosaic reads as albedo (avoid plastic/gloss).
          // With a roughness map, `roughness` is treated as a multiplier (Three.js behavior).
          roughness: 1.0,
          metalness: 0.0,

          // Disable bump mapping (we use a real normal map for Mars).
          bumpScale: 0.0,

          // DEM-derived normals + roughness proxy (see texture README for sources + generation notes).
          normalTexture: { url: 'static/textures/planets/mars-mola-normal-2k.png' },
          normalScale: 0.45,
          roughnessTexture: { url: 'static/textures/planets/mars-roughness-proxy-2k.png' },

          // Suppress ambient washout on the night side (Mars has no strong emissive features).
          nightAlbedo: 0.0008,
          terminatorTwilight: 0.08,
          // Subtle, seam-safe macro variation (no tiling textures).
          detailNoise: { strength: 0.035, scale: 10.0 },

          texture: {
            url: 'static/textures/planets/mars-viking-colorized-4k.jpg',
            // Full-color albedo texture; keep tint subtle so we don't lose surface contrast.
            color: '#ffffff',
          },
        },
        layers: [
          {
            kind: 'atmosphere',
            atmosphere: {
              // Very thin + subtle vs Earth.
              radiusRatio: 1.006,
              color: '#d9a16c',
              intensity: 0.14,
              rimPower: 2.8,
              sunBias: 0.9,
            },
          },
          {
            kind: 'aerosol',
            aerosol: {
              // Stylized warm dust/haze rim (non-physical).
              radiusRatio: 1.012,
              color: '#f0b07a',
              intensity: 0.05,
              rimPower: 3.8,
              sunBias: 0.85,
            },
          },
        ],
      },
      label: 'Mars',
    },
  },
  {
    id: 'JUPITER',
    orbitGuide: orbitGuide(4_332.589),
    body: 5,
    naifIds: { body: 599, barycenter: 5 },
    kind: 'planet',
    bodyFixedFrame: 'IAU_JUPITER',
    research: jupiterResearch,
    daylightPhaseDeg: 40,
    style: {
      radiusKm: 69_911,
      appearance: {
        figure: { meanRadiusKm: 69_911, equatorialRadiusKm: 71_492, polarRadiusKm: 66_854 },
        surface: { color: '#f4a261', highDetail: true },
        giantClouds: jupiterClouds,
      },
      label: 'Jupiter',
    },
  },
  {
    id: 'SATURN',
    orbitGuide: orbitGuide(10_759.22),
    body: 6,
    naifIds: { body: 699, barycenter: 6 },
    kind: 'planet',
    bodyFixedFrame: 'IAU_SATURN',
    research: saturnResearch,
    daylightPhaseDeg: 40,
    style: {
      radiusKm: 58_232,
      appearance: {
        figure: { meanRadiusKm: 58_232, equatorialRadiusKm: 60_268, polarRadiusKm: 54_364 },
        surface: { color: '#ddcfae' },
        giantClouds: saturnClouds,
        rings: {
          // C through A. Ring dimensions use the parent mean radius, independent of flattening.
          innerRadiusRatio: 74_491 / 58_232,
          outerRadiusRatio: 136_770 / 58_232,
          textureUrl: 'static/textures/planets/saturn-ring-coverage.png',
          color: '#d7c7a0',
        },
      },
      label: 'Saturn',
    },
  },
  {
    id: 'URANUS',
    orbitGuide: orbitGuide(30_685.4),
    body: 7,
    naifIds: { body: 799, barycenter: 7 },
    kind: 'planet',
    bodyFixedFrame: 'IAU_URANUS',
    research: uranusResearch,
    daylightPhaseDeg: 40,
    style: {
      radiusKm: 25_362,
      appearance: {
        figure: { meanRadiusKm: 25_362, equatorialRadiusKm: 25_559, polarRadiusKm: 24_973 },
        surface: { color: '#8ecae6' },
        uranusWeather: {
          preview: 'static/textures/planets/uranus-2022/preview.png',
          medium: 'static/textures/planets/uranus-2022/medium.png',
          full: 'static/textures/planets/uranus-2022/full.png',
        },
        rings: {
          // Narrow main rings from Six through Epsilon, with transparent margins.
          innerRadiusRatio: 41_500 / 25_362,
          outerRadiusRatio: 51_500 / 25_362,
          textureUrl: 'static/textures/planets/uranus-ring-coverage.png',
          color: '#6b7280',
        },
      },
      label: 'Uranus',
    },
  },
  {
    id: 'NEPTUNE',
    orbitGuide: orbitGuide(60_189),
    body: 8,
    naifIds: { body: 899, barycenter: 8 },
    kind: 'planet',
    bodyFixedFrame: 'IAU_NEPTUNE',
    daylightPhaseDeg: 40,
    style: {
      radiusKm: 24_622,
      appearance: {
        figure: { meanRadiusKm: 24_622, equatorialRadiusKm: 24_764, polarRadiusKm: 24_341 },
        surface: {
          color: '#4361ee',
          ...giantTwilight,
          texture: {
            color: '#ffffff',
            url: 'static/textures/planets/neptune.png',
          },
        },
      },
      label: 'Neptune',
    },
  },
  {
    id: 'MOON',
    orbitGuide: orbitGuide(27.321_661, 'EARTH'),
    body: 'MOON',
    naifIds: { body: 301 },
    kind: 'moon',
    bodyFixedFrame: 'IAU_MOON',
    style: {
      radiusKm: 1_737.4,
      appearance: {
        surface: {
          color: '#e9c46a',
          texture: {
            url: 'static/textures/planets/moon-lroc-4k.jpg',
          },
        },
      },
      label: 'Moon',
    },
  },
] as const
