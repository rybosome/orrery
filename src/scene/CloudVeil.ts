import * as THREE from 'three'
import type { BodyMeshUpdate, CreateBodyMeshOptions } from './BodyMesh.js'
import { createGiantMaps } from './giantMaps.js'
import weather from './cloudVeil.glsl?raw'

/** Illustrative attitude and cloud separation in units of the body radius. */
export interface VeilAppearance {
  prefix: string
  gap: number
  north: THREE.Vector3
  meridian: THREE.Vector3
  epoch: number
  period: number
}

/** Solve the attitude directly at ET so seeks and reversals never integrate frame deltas. */
export function veilRotation(style: VeilAppearance) {
  const east = new THREE.Vector3().crossVectors(style.north, style.meridian).normalize()
  const zero = new THREE.Vector3().crossVectors(east, style.north)
  const base = new THREE.Quaternion().setFromRotationMatrix(new THREE.Matrix4().makeBasis(zero, east, style.north))
  return (et: number, target: THREE.Quaternion) => {
    const turns = ((et - style.epoch) % style.period) / style.period
    return target.setFromAxisAngle(style.north, turns * Math.PI * 2).multiply(base)
  }
}

/** Shade two cloud decks on the one sphere used for scale, picking and depth. */
export function createCloudVeil(options: CreateBodyMeshOptions, style: VeilAppearance) {
  const geometry = new THREE.SphereGeometry(1, 192, 96).rotateX(Math.PI / 2)
  const material = new THREE.MeshStandardMaterial({ color: options.appearance.surface.color, roughness: 1 })
  const mesh = new THREE.Mesh(geometry, material)
  const rotate = veilRotation(style)
  const uniforms = {
    veilReady: new THREE.Uniform(false),
    veilLower: new THREE.Uniform<THREE.Texture | null>(null),
    veilOptics: new THREE.Uniform<THREE.Texture | null>(null),
    veilInset: new THREE.Uniform<THREE.Texture | null>(null),
    veilSurvey: new THREE.Uniform(false),
    veilGap: new THREE.Uniform(style.gap),
    veilSun: new THREE.Uniform(new THREE.Vector3(1, 0, 0)),
  }
  // Keep the scene's standard point light, ambient fill, depth and tone mapping.
  // Only the unlit mixture of the two decks replaces diffuse color.
  material.customProgramCacheKey = () => 'orrery-cloud-veil-v1'
  material.onBeforeCompile = (shader) => {
    Object.assign(shader.uniforms, uniforms)
    shader.vertexShader =
      `
      varying vec3 veilN,veilEye,veilL;
      varying vec2 veilUV;
      uniform vec3 veilSun;
    ` +
      shader.vertexShader.replace(
        '#include <project_vertex>',
        `
      #include <project_vertex>
      veilN=normal;
      veilUV=uv;
      veilEye=-mvPosition.xyz*mat3(modelViewMatrix);
      veilL=(mat3(viewMatrix)*veilSun)*mat3(modelViewMatrix);
    `,
      )
    shader.fragmentShader =
      weather +
      shader.fragmentShader.replace(
        '#include <color_fragment>',
        `
      #include <color_fragment>
      if(veilReady) diffuseColor.rgb=cloudDecks();
    `,
      )
  }
  const color = style.prefix + '2048-color.jpg'
  const optics = style.prefix + '2048-optics.png'
  const mips: Record<string, string> = import.meta.env.ORRERY_MIPS ?? {}
  let disposed = false
  const detail = createGiantMaps({
    maps: {
      preview: { color: mips[color] ?? color, optics: mips[optics] ?? optics },
      medium: { color, optics },
      full: { color, optics, survey: style.prefix + 'crossing.png' },
    },
    fullDiameterPx: 1152,
    deferUntil: options.deferTexturesUntil,
    invalidate: options.invalidate ?? options.refine?.invalidate,
    install: ({ color, optics, survey }) => {
      uniforms.veilLower.value = color
      uniforms.veilOptics.value = optics
      uniforms.veilInset.value = survey ?? null
      uniforms.veilSurvey.value = !!survey
      uniforms.veilReady.value = true
    },
  })
  const update: BodyMeshUpdate = ({ sunDirWorld, etSec }) => {
    rotate(etSec, mesh.quaternion)
    uniforms.veilSun.value.copy(sunDirWorld)
  }
  return {
    mesh,
    detail,
    update,
    ready: detail.ready.catch((error) => {
      if (!disposed) console.warn('Cloud maps unavailable', options.bodyId, error)
    }),
    dispose() {
      disposed = true
      detail.dispose()
      uniforms.veilLower.value = uniforms.veilOptics.value = uniforms.veilInset.value = null
      material.dispose()
      geometry.dispose()
    },
  }
}
