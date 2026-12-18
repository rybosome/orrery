import * as THREE from 'three'
import { RADIANCE_LAYER } from '../renderLayers.js'
import type { BodyMeshUpdate, CreateBodyMeshOptions } from './BodyMesh.js'
import { createBodyGeometry } from './bodyFigure.js'
import { giantLayerId, type GiantAppearance, type GiantLayer } from './GiantClouds.js'
import { createGiantMaps } from './giantMaps.js'
import radiance from './saturn.glsl?raw'

const vertex = /* glsl */ `
  #include <common>
  #include <logdepthbuf_pars_vertex>
  uniform float toEquator;
  uniform vec3 wedge;
  varying vec3 local;
  varying vec2 weather;
  void main(){
    local=position*toEquator;
    #ifdef LIMB
      local*=1.010;
    #endif
    weather=uv;
    vec3 p=position;
    #ifdef RING_PLANE
      // Integrate the vanishing area across a reconstruction footprint.
      // Keep the physical ray and radius independent of the raster support.
      p.z=dot(p.xy,wedge.xy);
    #endif
    vec4 mvPosition=modelViewMatrix*vec4(p,1.);
    gl_Position=projectionMatrix*mvPosition;
    #include <logdepthbuf_vertex>
  }`

/** A single body-fixed frame in equatorial radii for both ray tests.
 * Neither the distance exaggeration nor the camera enters the solar beam. */
export function createSaturn(options: CreateBodyMeshOptions, clouds: GiantAppearance) {
  const { appearance } = options
  if (Object.values(clouds.maps).some((maps) => maps && !maps.beam))
    throw new Error('Every Saturn map level requires an angular ring table')
  const figure = appearance.figure
  if (!figure || !appearance.rings) throw new Error('Saturn requires its oblate figure and ring bounds')
  const { meanRadiusKm: mean, equatorialRadiusKm: a, polarRadiusKm: b } = figure
  const mesh = new THREE.Mesh(createBodyGeometry(appearance), new THREE.MeshStandardMaterial())
  // The authored table extends beyond C through A to include the F ring.
  const outerKm = 141500
  const plane = new THREE.Mesh(
    new THREE.RingGeometry(66500 / mean, outerKm / mean, 1024),
    new THREE.MeshStandardMaterial({
      side: THREE.DoubleSide,
      transparent: true,
      depthWrite: false,
      premultipliedAlpha: true,
    }),
  )
  plane.name = 'Saturn rings'
  plane.material.forceSinglePass = true
  plane.visible = false
  plane.raycast = () => {}
  const haze = new THREE.Mesh(
    mesh.geometry,
    // Far faces fail depth on the solid globe, including pixels at the
    // inscribed mesh boundary where the analytic tangent is slightly higher.
    new THREE.MeshStandardMaterial({
      side: THREE.BackSide,
      transparent: true,
      premultipliedAlpha: true,
      depthWrite: false,
    }),
  )
  haze.name = 'Saturn limb'
  haze.scale.setScalar(1.01)
  haze.renderOrder = -1
  haze.raycast = () => {}
  mesh.add(plane, haze)
  const pixels = new THREE.Vector2()
  const uniforms = {
    wedge: new THREE.Uniform(new THREE.Vector3(0, 0, 1)),
    toEquator: new THREE.Uniform(mean / a),
    polarRatio: new THREE.Uniform(b / a),
    equatorKm: new THREE.Uniform(a),
    eye: new THREE.Uniform(new THREE.Vector3()),
    sun: new THREE.Uniform(new THREE.Vector3(1, 0, 0)),
    solarRadius: new THREE.Uniform(0.0005),
    cloudColor: new THREE.Uniform<THREE.Texture | null>(null),
    fields: new THREE.Uniform<THREE.Texture | null>(null),
    beam: new THREE.Uniform<THREE.Texture | null>(null),
    energy: new THREE.Uniform(1),
    loaded: new THREE.Uniform(false),
    hasTable: new THREE.Uniform(false),
    scaleColor: new THREE.Uniform(clouds.colorScale),
    calibrated: new THREE.Uniform(clouds.calibrated ?? false),
    sampleLayer: new THREE.Uniform(giantLayerId(clouds.layer ?? 'all')),
    fallback: new THREE.Uniform(new THREE.Color(appearance.surface.color)),
  }
  const sunWorld = new THREE.Vector3(1, 0, 0)
  const inverse = new THREE.Matrix4()
  // Recompute even if only the plane is in the frustum, or the clock is paused.
  let allowFull = true
  for (const object of [mesh, plane, haze]) {
    object.layers.set(RADIANCE_LAYER)
    const sheet = object === plane
    const variant = sheet ? '#define RING_PLANE\n' : object === haze ? '#define LIMB\n' : ''
    object.material.customProgramCacheKey = () => 'saturn-v2' + variant
    object.material.onBeforeCompile = (shader) => {
      Object.assign(shader.uniforms, uniforms)
      shader.vertexShader = variant + vertex
      shader.fragmentShader = variant + radiance
    }
    object.onBeforeRender = (_r, _s, camera) => {
      allowFull = (_r.capabilities?.maxTextureSize ?? 8192) >= 8192
      inverse.copy(mesh.matrixWorld).invert()
      uniforms.eye.value
        .setFromMatrixPosition(camera.matrixWorld)
        .applyMatrix4(inverse)
        .multiplyScalar(mean / a)
      if (sheet) {
        const e = uniforms.eye.value
        const radial = Math.hypot(e.x, e.y)
        const elevation = Math.abs(e.z) / e.length()
        const h = _r.getDrawingBufferSize(pixels).y
        const support = Math.min(0.035, (1.7 * e.length()) / (h * camera.projectionMatrix.elements[5]))
        const extra = Math.max(0, support - elevation)
        const slope = (-Math.sign(e.z) * extra) / Math.max(0.00001, radial)
        uniforms.wedge.value.set(e.x * slope, e.y * slope, elevation / Math.max(0.000001, support, elevation))
      }
      uniforms.sun.value.copy(sunWorld).transformDirection(inverse)
    }
  }
  const update: BodyMeshUpdate = ({ sunDirWorld, sunLightIntensity = 2.1, sunDistanceKm }) => {
    sunWorld.copy(sunDirWorld)
    uniforms.energy.value = sunLightIntensity / 2.1
    uniforms.solarRadius.value = sunDistanceKm && sunDistanceKm > 695700 ? 695700 / sunDistanceKm : 0.0005
  }
  const invalidate = options.invalidate ?? options.refine?.invalidate
  let disposed = false
  function setGiantDisplay(layer: GiantLayer, calibrated: boolean) {
    uniforms.sampleLayer.value = giantLayerId(layer)
    uniforms.calibrated.value = calibrated
    mesh.material.visible = !['rings', 'reflection', 'transmission', 'planetShadow', 'through'].includes(layer)
    haze.visible = ['all', 'atmosphere', 'direct', 'haze'].includes(layer)
    plane.material.visible = [
      'all',
      'direct',
      'indirect',
      'rings',
      'reflection',
      'transmission',
      'planetShadow',
      'through',
    ].includes(layer)
    invalidate?.()
  }
  setGiantDisplay(clouds.layer ?? 'all', clouds.calibrated ?? false)
  const maps = createGiantMaps({
    maps: clouds.maps,
    deferUntil: options.deferTexturesUntil,
    invalidate,
    install: ({ color, optics, beam }, level) => {
      if (!beam) throw new Error('Missing angular ring table')
      uniforms.beam.value = beam
      uniforms.hasTable.value = plane.visible = true
      uniforms.cloudColor.value = color
      uniforms.fields.value = optics
      uniforms.loaded.value = true
      mesh.userData.mapLevel = level
    },
  })
  const detail = {
    ...maps,
    setView(diameter: number, focused: boolean, lowMemory = false) {
      maps.setView(diameter, focused, lowMemory || !allowFull)
    },
  }
  const ready = detail.ready.catch((error) => {
    if (!disposed) console.warn('Saturn fields unavailable', error)
  })
  return {
    mesh,
    detail,
    detailExtentKm: outerKm,
    update,
    ready,
    setGiantDisplay,
    dispose() {
      if (disposed) return
      disposed = true
      detail.dispose()
      mesh.remove(plane, haze)
      uniforms.beam.value = uniforms.cloudColor.value = uniforms.fields.value = null
      for (const object of [mesh, plane, haze]) {
        if (object !== haze) object.geometry.dispose()
        object.material.dispose()
      }
    },
  }
}
