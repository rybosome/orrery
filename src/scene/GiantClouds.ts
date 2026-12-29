import * as THREE from 'three'

import type { CreateBodyMeshOptions, BodyMeshUpdate } from './BodyMesh.js'
import { createBodyGeometry } from './bodyFigure.js'
import { createGiantMaps, type GiantMaps } from './giantMaps.js'
import radiance from './giantClouds.glsl?raw'
import neptuneRadiance from './neptune.glsl?raw'
import neptuneVertex from './neptuneVertex.glsl?raw'

// Residual after integrating the cloud model over a distant disk. Fit to
// Mayorga et al. (2016), table 2, RED/GRN/BL1. Anchor the three channels
// at 40 degrees and hold the gain beyond 140, where data are sparse.
const coefficients = [
  [0.855, 0.855, 0.855],
  [-0.201345516, -0.207283723, -0.315781142],
  [0.325677934, 0.371274767, 0.401915615],
  [-0.082435431, -0.588211081, -0.174748425],
  [1.304542936, 2.271079743, 1.330118704],
  [0.78330285, 0.843961065, 0.539224734],
  [-4.301815353, -6.744297636, -3.82104045],
  [3.290379658, 5.266666075, 2.929282711],
]

/** Evaluate the fitted spectral residual at the center-of-body phase cosine. */
export function giantPhaseGain(cosine: number, target: THREE.Vector3) {
  const x = Math.min(1, (THREE.MathUtils.radToDeg(Math.acos(THREE.MathUtils.clamp(cosine, -1, 1))) - 40) / 100)
  target.set(0, 0, 0)
  for (let i = coefficients.length - 1; i >= 0; --i) {
    const [r, g, b] = coefficients[i]
    target.set(target.x * x + r, target.y * x + g, target.z * x + b)
  }
  return target
}

const layers = ['all', 'deep', 'upper', 'haze', 'clear', 'intrinsic', 'coverage', 'opticalDepth'] as const
export const saturnLayers = {
  atmosphere: 'Atmosphere alone',
  rings: 'Rings alone',
  reflection: 'Reflected light',
  transmission: 'Beam transmission',
  ringShadow: 'Ring shadow on clouds',
  planetShadow: 'Globe shadow on rings',
  indirect: 'Mutual illumination',
  direct: 'Without mutual illumination',
  through: 'Transmitted light',
} as const
export type GiantLayer = (typeof layers)[number] | keyof typeof saturnLayers
/** Stable shared preview indices, followed by Saturn's radiometric views. */
export function giantLayerId(layer: GiantLayer) {
  return [...layers, ...Object.keys(saturnLayers)].indexOf(layer)
}
/** Coupled radiance inputs and optional preview overrides for a cloudy body. */
export interface GiantAppearance {
  maps: GiantMaps
  /** Select independent photometry without changing the mesh, loader or rotation. */
  profile?: 'neptune'
  /** Linear headroom after the hardware sRGB decode. */
  colorScale: number
  layer?: GiantLayer
  calibrated?: boolean
}

/** Opaque atmospheric lower boundary. Geometry, picking and SPICE rotation
 * stay with the body. The local shading model owns all cloud illumination.
 */
export function createGiantClouds(options: CreateBodyMeshOptions, cloud: GiantAppearance) {
  const geometry = createBodyGeometry(options.appearance)
  const material = new THREE.MeshStandardMaterial({ color: options.appearance.surface.color })
  const mesh = new THREE.Mesh(geometry, material)
  const uniforms = {
    cloudColor: new THREE.Uniform<THREE.Texture | null>(null),
    opticalFields: new THREE.Uniform<THREE.Texture | null>(null),
    toSun: new THREE.Uniform(new THREE.Vector3(1, 0, 0)),
    wakeAtlas: new THREE.Uniform<THREE.Texture | null>(null),
    hasWake: new THREE.Uniform(false),
    grazing: new THREE.Uniform(0),
    phaseGain: new THREE.Uniform(new THREE.Vector3()),
    energy: new THREE.Uniform(1),
    scaleColor: new THREE.Uniform(cloud.colorScale),
    sampleLayer: new THREE.Uniform(giantLayerId(cloud.layer ?? 'all')),
    calibrated: new THREE.Uniform(cloud.calibrated ?? false),
    loaded: new THREE.Uniform(false),
  }
  // Preserve the standard material interface used by the inspector and preview.
  // We replace the illumination loop entirely. No Lambert term or global fill.
  const neptune = cloud.profile === 'neptune'
  material.customProgramCacheKey = () => (neptune ? 'orrery-neptune-v01' : 'orrery-giant-atmosphere-v1')
  material.onBeforeCompile = (shader) => {
    Object.assign(shader.uniforms, uniforms)
    shader.vertexShader = neptune
      ? neptuneVertex
      : `
      varying vec3 vN;
      varying vec3 vEye;
      varying vec2 vWeather;
      #include <common>
      #include <logdepthbuf_pars_vertex>
      void main() {
        vec4 mvPosition = modelViewMatrix * vec4(position,1.);
        vEye = -mvPosition.xyz;
        vN = normalMatrix * normal;
        vWeather = uv;
        gl_Position = projectionMatrix * mvPosition;
        #include <logdepthbuf_vertex>
      }`
    shader.fragmentShader = neptune ? neptuneRadiance : radiance
  }
  const eye = new THREE.Vector3()
  const center = new THREE.Vector3()
  mesh.onBeforeRender = (_renderer, _scene, camera) => {
    if (neptune) return
    eye.setFromMatrixPosition(camera.matrixWorld)
    center.setFromMatrixPosition(mesh.matrixWorld)
    const cosine = eye.sub(center).normalize().dot(uniforms.toSun.value)
    giantPhaseGain(cosine, uniforms.phaseGain.value)
    // Cassini ISS green transects at ~120°. Blend out for the OPAL portrait.
    uniforms.grazing.value = 0.3854 * THREE.MathUtils.smoothstep(0.5 - 0.5 * cosine, 0.13, 0.75)
  }
  let disposed = false
  const detail = createGiantMaps({
    maps: cloud.maps,
    deferUntil: options.deferTexturesUntil,
    invalidate: options.invalidate ?? options.refine?.invalidate,
    install: ({ color, optics, wake }, level) => {
      uniforms.hasWake.value = !!wake
      uniforms.wakeAtlas.value = wake ?? null
      uniforms.cloudColor.value = color
      uniforms.opticalFields.value = optics
      uniforms.loaded.value = true
      mesh.userData.mapLevel = level
    },
  })
  const update: BodyMeshUpdate = ({ sunDirWorld, sunLightIntensity = 2.1 }) => {
    uniforms.toSun.value.copy(sunDirWorld)
    uniforms.energy.value = sunLightIntensity / 2.1
  }
  return {
    mesh,
    detail,
    update,
    ready: detail.ready.catch((error) => {
      if (!disposed) console.warn('Giant map pair unavailable', options.bodyId, error)
    }),
    setGiantDisplay(layer: GiantLayer, calibrated: boolean) {
      uniforms.sampleLayer.value = giantLayerId(layer)
      uniforms.calibrated.value = calibrated
      options.invalidate?.()
    },
    dispose() {
      if (disposed) return
      disposed = true
      detail.dispose()
      uniforms.wakeAtlas.value = uniforms.cloudColor.value = uniforms.opticalFields.value = null
      material.dispose()
      geometry.dispose()
    },
  }
}
