import * as THREE from 'three'
import { RADIANCE_LAYER } from '../renderLayers.js'
import { VENUS_CLOUD_RADIUS_KM } from '../scenes/venus.js'
import type { BodyMeshUpdate, CreateBodyMeshOptions } from './BodyMesh.js'
import { giantLayerId, type GiantLayer } from './GiantClouds.js'
import { createGiantMaps, type GiantMaps } from './giantMaps.js'
import radiance from './venus.glsl?raw'

export const VENUS_WEATHER_ET = 535760153.36768335
const deck = VENUS_CLOUD_RADIUS_KM / 6051.8
const meanSolarKm = 0.72333 * 149597870.7

// The GPU never sees ephemeris seconds. Reduce each longitude independently
// in double precision. Keep deformation bounded even for multi-century jumps.
/** Inverse zonal displacement in turns, then bounded zonal and meridional shear in radians. */
export function venusFlow(etSec: number, result: THREE.Vector4) {
  const h = (etSec - VENUS_WEATHER_ET) / 3600
  const degrees = 3.325 * h
  return result.set(
    (degrees % 360) / 360,
    ((degrees * 0.833) % 360) / 360,
    THREE.MathUtils.degToRad(3.325 * 11 * Math.sin(h / 11)),
    THREE.MathUtils.degToRad(9 * Math.sin(h / 9)),
  )
}

// Five-degree samples of the v1 uniform-cloud normalization to the visual
// phase curve (Mallama & Hilton 2018, Eq 3). Stop the fit at 160 degrees.
// The extreme arc is set by the tangent source, never by dividing by zero area.
const gains = [
  1.031324, 1.031452, 1.023114, 1.008098, 0.988171, 0.965012, 0.94014, 0.914886, 0.890383, 0.867578, 0.847253, 0.830061,
  0.816556, 0.807231, 0.803376, 0.80593, 0.817108, 0.83949, 0.873651, 0.920341, 0.980604, 1.055908, 1.148284, 1.260524,
  1.396434, 1.561144, 1.761352, 2.018563, 2.376214, 2.899951, 3.71948, 5.113355, 7.753879,
]
/** Relative gain at the center phase angle, degrees. */
export function venusPhaseGain(angle: number) {
  const x = THREE.MathUtils.clamp(angle / 5, 0, gains.length - 1)
  const i = Math.min(Math.floor(x), gains.length - 2)
  return THREE.MathUtils.lerp(gains[i], gains[i + 1], x - i)
}

const vertex = /* glsl */ `
#include <common>
#include <logdepthbuf_pars_vertex>
varying vec3 local;
uniform float inDeckUnits;
void main(){
  local=position*inDeckUnits;
  vec4 mvPosition=modelViewMatrix*vec4(position,1.);
  gl_Position=projectionMatrix*mvPosition;
  #include <logdepthbuf_vertex>
}`

/** Analytic ray intersections in a single, body-fixed, premultiplied pass. */
export function createVenus(options: CreateBodyMeshOptions, maps: GiantMaps) {
  const geometry = new THREE.SphereGeometry(deck * 1.007, 160, 80)
  const material = new THREE.MeshStandardMaterial({ transparent: true, premultipliedAlpha: true })
  const mesh = new THREE.Mesh(geometry, material)
  mesh.layers.set(RADIANCE_LAYER)
  mesh.name = 'Venus clouds and upper haze'
  const uniforms = {
    inDeckUnits: new THREE.Uniform(1 / deck),
    eye: new THREE.Uniform(new THREE.Vector3()),
    sun: new THREE.Uniform(new THREE.Vector3(1, 0, 0)),
    wind: new THREE.Uniform(new THREE.Vector4()),
    phaseDeg: new THREE.Uniform(40),
    phaseGain: new THREE.Uniform(1),
    energy: new THREE.Uniform(1),
    solarRadius: new THREE.Uniform(0.0064),
    weather: new THREE.Uniform<THREE.Texture | null>(null),
    optical: new THREE.Uniform<THREE.Texture | null>(null),
    loaded: new THREE.Uniform(false),
    calibrated: new THREE.Uniform(false),
    sampleLayer: new THREE.Uniform(0),
  }
  const sunWorld = new THREE.Vector3(1, 0, 0)
  const inverse = new THREE.Matrix4()
  let canLoadFull = true
  const invalidate = options.invalidate ?? options.refine?.invalidate
  material.customProgramCacheKey = () => 'venus-v1'
  material.onBeforeCompile = (shader) => {
    Object.assign(shader.uniforms, uniforms)
    shader.vertexShader = vertex
    shader.fragmentShader = radiance
  }
  mesh.onBeforeRender = (renderer, _scene, camera) => {
    canLoadFull = renderer.capabilities.maxTextureSize >= 4096
    inverse.copy(mesh.matrixWorld).invert()
    const eye = uniforms.eye.value
      .setFromMatrixPosition(camera.matrixWorld)
      .applyMatrix4(inverse)
      .multiplyScalar(1 / deck)
    const sun = uniforms.sun.value.copy(sunWorld).transformDirection(inverse)
    const phase = THREE.MathUtils.radToDeg(eye.angleTo(sun))
    uniforms.phaseDeg.value = phase
    uniforms.phaseGain.value = venusPhaseGain(phase)
    // Allow a camera in the tenuous outer shell to see the opaque deck.
    const side = eye.length() < 1.007 ? THREE.BackSide : THREE.FrontSide
    if (material.side !== side) {
      material.side = side
      material.needsUpdate = true
    }
  }
  let circulation: 'shear' | 'rigid' | 'frozen' = 'shear'
  function setVenusFlow(mode: typeof circulation) {
    circulation = mode
  }
  const update: BodyMeshUpdate = ({ etSec, sunDirWorld, sunLightIntensity = 2.1, sunDistanceKm }) => {
    sunWorld.copy(sunDirWorld)
    const wind = venusFlow(circulation === 'frozen' ? VENUS_WEATHER_ET : etSec, uniforms.wind.value)
    if (circulation === 'rigid') wind.set(wind.x, wind.x, 0, 0)
    const distance = sunDistanceKm && sunDistanceKm > 695700 ? sunDistanceKm : meanSolarKm
    uniforms.solarRadius.value = 695700 / distance
    uniforms.energy.value = (sunLightIntensity / 2.1) * (meanSolarKm / distance) ** 2
  }
  const loader = createGiantMaps({
    maps,
    linearColor: true,
    fullDiameterPx: 205,
    invalidate,
    deferUntil: options.deferTexturesUntil,
    install({ color, optics }, level) {
      uniforms.weather.value = color
      uniforms.optical.value = optics
      uniforms.loaded.value = true
      mesh.userData.mapLevel = level
    },
  })
  const detail = {
    ...loader,
    setView(diameter: number, focused: boolean, lowMemory = false) {
      loader.setView(diameter, focused, lowMemory || !canLoadFull)
    },
  }
  let disposed = false
  const ready = loader.ready.catch((error) => {
    if (!disposed) console.warn('Venus cloud fields unavailable', error)
  })
  function setGiantDisplay(layer: GiantLayer, calibrated: boolean) {
    uniforms.sampleLayer.value = giantLayerId(layer)
    uniforms.calibrated.value = calibrated
  }
  return {
    mesh,
    update,
    ready,
    detail,
    setVenusFlow,
    detailExtentKm: VENUS_CLOUD_RADIUS_KM * 1.007,
    setGiantDisplay,
    dispose() {
      if (disposed) return
      disposed = true
      loader.dispose()
      uniforms.weather.value = uniforms.optical.value = null
      geometry.dispose()
      material.dispose()
    },
  }
}
