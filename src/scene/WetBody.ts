import * as THREE from 'three'
import type { CreateBodyMeshOptions, BodyMeshUpdate } from './BodyMesh.js'
import { createWetMaps } from './wetMaps.js'
import radiance from './wet.glsl?raw'

/** Physical atlas, stellar illumination and camera white balance for The Breakwater. */
export interface WetAppearance {
  prefix: string
  radiusKm: number
  sunDiameterDeg: number
  color: string
  intensity: number
  tint: [number, number, number]
}

/** Use the same sphere for picking, depth and both optical paths through the weather. */
export function createWetBody(options: CreateBodyMeshOptions, style: WetAppearance) {
  const geometry = new THREE.SphereGeometry(1, 192, 96)
  geometry.rotateX(Math.PI / 2)
  const material = new THREE.MeshStandardMaterial({ color: options.appearance.surface.color })
  const mesh = new THREE.Mesh(geometry, material)
  const maps = createWetMaps({
    prefix: style.prefix,
    adaptive: !!(options.refine || options.deferTexturesUntil),
    deferUntil: options.deferTexturesUntil,
    invalidate: options.invalidate ?? options.refine?.invalidate,
  })
  const uniforms = {
    ...maps.samplers,
    wetLevel: maps.wetLevel,
    wetInset: maps.wetInset,
    uSunDirWorld: new THREE.Uniform(new THREE.Vector3(1, 0, 0)),
    wetStar: new THREE.Uniform(new THREE.Color(style.color)),
    wetTint: new THREE.Uniform(new THREE.Vector3(...style.tint)),
    wetEnergy: new THREE.Uniform(1),
    wetRadius: new THREE.Uniform(style.radiusKm),
    wetStarRadius: new THREE.Uniform(THREE.MathUtils.degToRad(style.sunDiameterDeg / 2)),
    wetMode: new THREE.Uniform(0),
    wetRaw: new THREE.Uniform(false),
  }
  material.customProgramCacheKey = () => 'orrery-wet-v1'
  material.onBeforeCompile = (shader) => {
    Object.assign(shader.uniforms, uniforms)
    shader.vertexShader = `
    #include <common>
    #include <logdepthbuf_pars_vertex>
    varying vec3 wetN,wetV,wetL;
    uniform vec3 uSunDirWorld;
    void main(){
      vec4 mvPosition=modelViewMatrix*vec4(position,1.);
      wetN=normal;
      wetV=-mvPosition.xyz*mat3(modelViewMatrix);
      wetL=(mat3(viewMatrix)*uSunDirWorld)*mat3(modelViewMatrix);
      gl_Position=projectionMatrix*mvPosition;
      #include <logdepthbuf_vertex>
    }`
    shader.fragmentShader = radiance
  }
  mesh.userData.optics = uniforms
  const update: BodyMeshUpdate = ({ sunDirWorld, sunLightIntensity = style.intensity }) => {
    uniforms.uSunDirWorld.value.copy(sunDirWorld)
    uniforms.wetEnergy.value = sunLightIntensity / style.intensity
  }
  return {
    mesh,
    update,
    detail: maps.detail,
    ready: maps.detail.ready,
    getWetSurveyLoaded: () => maps.wetInset.value > 0,
    setWetDisplay(mode: number, calibrated: boolean, neutral: boolean) {
      uniforms.wetMode.value = mode
      uniforms.wetRaw.value = calibrated
      if (neutral) {
        uniforms.wetStar.value.setRGB(1, 0.991, 0.977)
        uniforms.wetTint.value.setScalar(1)
      } else {
        uniforms.wetStar.value.set(style.color)
        uniforms.wetTint.value.fromArray(style.tint)
      }
    },
    dispose() {
      maps.detail.dispose()
      geometry.dispose()
      material.dispose()
    },
  }
}
