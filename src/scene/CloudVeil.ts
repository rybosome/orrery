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
  /** Where present the inset stores coverage, brightness and crest height. */
  relief?: { center: THREE.Vector2; rise: number; base: THREE.Vector3; crest: THREE.Vector3 }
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
    veilSurveyCenter: new THREE.Uniform(style.relief?.center ?? new THREE.Vector2(190 / 360, 0.5)),
    veilRise: new THREE.Uniform(style.relief?.rise ?? 0),
    veilBase: new THREE.Uniform(style.relief?.base),
    veilCrest: new THREE.Uniform(style.relief?.crest),
    veilSun: new THREE.Uniform(new THREE.Vector3(1, 0, 0)),
  }
  // Keep the scene's standard point light, ambient fill, depth and tone mapping.
  // On c and d the crest height also perturbs the surface normal.
  material.customProgramCacheKey = () => (style.relief ? 'orrery-cloud-relief-v1' : 'orrery-cloud-veil-v1')
  material.onBeforeCompile = (shader) => {
    Object.assign(shader.uniforms, uniforms)
    shader.vertexShader =
      `
      varying vec3 veilN,veilEye,veilL;
      varying vec2 veilUV;
      uniform vec3 veilSun;
      varying float veilRadius;
    ` +
      shader.vertexShader.replace(
        '#include <project_vertex>',
        `
      #include <project_vertex>
      veilRadius=length(modelViewMatrix[0].xyz);
      veilN=normal;
      veilUV=uv;
      veilEye=-mvPosition.xyz*mat3(modelViewMatrix);
      veilL=(mat3(viewMatrix)*veilSun)*mat3(modelViewMatrix);
    `,
      )
    shader.fragmentShader =
      (style.relief ? '#define VEIL_RELIEF\n' : '') +
      weather +
      shader.fragmentShader.replace(
        '#include <color_fragment>',
        `
      #include <color_fragment>
      if(veilReady) diffuseColor.rgb=cloudDecks();
    `,
      )
    if (style.relief) {
      shader.fragmentShader = shader.fragmentShader.replace(
        '#include <normal_fragment_maps>',
        `
        #include <normal_fragment_maps>
        // Use the smooth tangent plane so a flat patch cannot reveal triangle edges.
        vec3 dx = dFdx(-vViewPosition) / veilRadius;
        vec3 dy = dFdy(-vViewPosition) / veilRadius;
        dx += normal * (dFdx(veilHeight) - dot(normal, dx));
        dy += normal * (dFdy(veilHeight) - dot(normal, dy));
        vec3 slope = cross(dx, dy);
        if (veilReady && dot(slope, normal) > 0.) normal = normalize(mix(normal, normalize(slope), .7));
      `,
      )
    }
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
