import * as THREE from 'three'
import type { BodyMeshUpdate, CreateBodyMeshOptions } from './BodyMesh.js'
import { createBodyGeometry } from './bodyFigure.js'
import type { GiantLayer } from './GiantClouds.js'
import { createMapLevels } from './giantMaps.js'
import { loadTextureCached } from './loadTextureCached.js'
import { createUranusRings } from './UranusRings.js'
import radiance from './uranus.glsl?raw'

export type UranusWeather = { preview: string; medium?: string; full?: string }

async function loadWeather(url: string) {
  const { texture, release } = await loadTextureCached(url, { colorSpace: THREE.NoColorSpace, highDetail: true })
  const { width, height } = texture.image ?? {}
  if (!height || width !== 2 * height) {
    release()
    throw new Error('Expected 2:1 Uranus weather fields')
  }
  if (texture.wrapS !== THREE.RepeatWrapping || texture.anisotropy !== 16) {
    texture.wrapS = THREE.RepeatWrapping
    texture.wrapT = THREE.ClampToEdgeWrapping
    texture.anisotropy = 16
    texture.generateMipmaps = true
    texture.minFilter = THREE.LinearMipmapLinearFilter
    texture.needsUpdate = true
  }
  return { textures: texture, release }
}

/** C22b weather with independent observer and solar paths through the rings. */
export function createUranus(options: CreateBodyMeshOptions, maps: UranusWeather) {
  const { appearance } = options
  const geometry = createBodyGeometry(appearance)
  const material = new THREE.MeshStandardMaterial({ color: appearance.surface.color })
  const mesh = new THREE.Mesh(geometry, material)
  const uniforms = {
    fields: new THREE.Uniform<THREE.Texture | null>(null),
    loaded: new THREE.Uniform(false),
    toSun: new THREE.Uniform(new THREE.Vector3(1, 0, 0)),
    energy: new THREE.Uniform(1),
    oblique: new THREE.Uniform(1),
    calibrated: new THREE.Uniform(false),
  }
  const rings = createUranusRings(mesh, !!appearance.rings, uniforms.energy)
  material.customProgramCacheKey = () => 'orrery-uranus-M-v1'
  material.onBeforeCompile = (shader) => {
    Object.assign(shader.uniforms, uniforms, rings.uniforms)
    shader.vertexShader = `
      varying vec3 ringLocal, vN, vEye;
      varying vec2 vWeather;
      #include <common>
      #include <logdepthbuf_pars_vertex>
      void main(){
        vec4 mvPosition=modelViewMatrix*vec4(position,1.);
        vN=normalMatrix*normal;
        vEye=-mvPosition.xyz;
        ringLocal=position; vWeather=uv;
        gl_Position=projectionMatrix*mvPosition;
        #include <logdepthbuf_vertex>
      }`
    shader.fragmentShader = rings.receiver + radiance
  }
  // Measure phase at body center even in an off-axis view.
  const observer = new THREE.Vector3(),
    center = new THREE.Vector3()
  mesh.onBeforeRender = (_renderer, _scene, camera) => {
    rings.pose(camera)
    observer.setFromMatrixPosition(camera.matrixWorld)
    center.setFromMatrixPosition(mesh.matrixWorld)
    const cosine = observer.sub(center).normalize().dot(uniforms.toSun.value)
    uniforms.oblique.value = THREE.MathUtils.smoothstep(1 - cosine, 0.005, 0.2)
  }
  const update: BodyMeshUpdate = ({ sunDirWorld, sunLightIntensity = 2.1, etSec, sunDistanceKm }) => {
    uniforms.toSun.value.copy(sunDirWorld).normalize()
    uniforms.energy.value = sunLightIntensity / 2.1
    rings.update(uniforms.toSun.value, etSec, sunDistanceKm)
  }
  let disposed = false
  const invalidate = options.invalidate ?? options.refine?.invalidate
  const detail = createMapLevels({
    maps,
    load: loadWeather,
    deferUntil: options.deferTexturesUntil,
    invalidate,
    install: (fields, level) => {
      uniforms.fields.value = fields
      uniforms.loaded.value = true
      mesh.userData.mapLevel = level
    },
  })
  const ready = detail.ready.catch((error) => {
    if (!disposed) console.warn('Using analytic Uranus haze without local weather', error)
  })
  return {
    mesh,
    ready,
    detail,
    update,
    setGiantDisplay(layer: GiantLayer, calibrated: boolean) {
      rings.display(layer)
      uniforms.calibrated.value = calibrated
      invalidate?.()
    },
    dispose() {
      if (disposed) return
      disposed = true
      detail.dispose()
      uniforms.fields.value = null
      rings.dispose()
      geometry.dispose()
      material.dispose()
    },
  }
}
