import * as THREE from 'three'
import { EffectComposer } from 'three/examples/jsm/postprocessing/EffectComposer.js'
import { OutputPass } from 'three/examples/jsm/postprocessing/OutputPass.js'
import { RenderPass } from 'three/examples/jsm/postprocessing/RenderPass.js'
import { SavePass } from 'three/examples/jsm/postprocessing/SavePass.js'
import { ShaderPass } from 'three/examples/jsm/postprocessing/ShaderPass.js'
import { UnrealBloomPass } from 'three/examples/jsm/postprocessing/UnrealBloomPass.js'
import { STAR_BLOOM_LAYER } from '../renderLayers.js'
import type { StarPostprocessMode, StarToneMap } from '../runtimeConfig/sceneCanvasRuntimeConfig.js'

export type StarPostprocessConfig = {
  mode: StarPostprocessMode
  exposure: number
  toneMap: StarToneMap
  bloom: {
    threshold: number
    strength: number
    radius: number
    resolutionScale: number
  }
}

export type StarPostprocessUpdate = {
  exposure?: number
  toneMap?: StarToneMap
  bloom?: Partial<StarPostprocessConfig['bloom']>
}

const toneMapModes: Record<StarToneMap, number> = { none: 0, filmic: 1, acesLike: 2 }

const toneMapping = /* glsl */ `
  uniform float exposure;
  uniform int toneMapMode;

  vec3 mapColor(vec3 color) {
    vec3 x = color * exposure;
    if (toneMapMode == 1) {
      x = max(vec3(0.0), x - 0.004);
      return (x * (6.2 * x + 0.5)) / (x * (6.2 * x + 1.7) + 0.06);
    }
    if (toneMapMode == 2) {
      // Narkowicz 2015, ACES Filmic Tone Mapping Curve (approx).
      return clamp((x * (2.51 * x + 0.03)) / (x * (2.43 * x + 0.59) + 0.14), 0.0, 1.0);
    }
    return x;
  }
`

function shaderPass(uniforms: Record<string, THREE.IUniform>, fragmentShader: string) {
  // Passing the material itself prevents ShaderPass from cloning shared uniforms and render targets.
  return new ShaderPass(
    new THREE.ShaderMaterial({
      uniforms,
      depthTest: false,
      depthWrite: false,
      vertexShader: /* glsl */ `
      varying vec2 vUv;
      void main() {
        vUv = uv;
        gl_Position = vec4(position.xy, 0.0, 1.0);
      }
    `,
      fragmentShader: 'varying vec2 vUv;\n' + fragmentShader,
    }),
  )
}

function outputPass(blending: THREE.Blending) {
  const pass = new OutputPass()
  pass.material.transparent = true
  pass.material.blending = blending
  pass.material.depthTest = false
  pass.material.depthWrite = false
  return pass
}

/** Create the shared foreground and halo passes, or skip all allocations when disabled. */
export function createStarPostprocessing(
  renderer: THREE.WebGLRenderer,
  scene: THREE.Scene,
  camera: THREE.Camera,
  config: StarPostprocessConfig,
) {
  if (config.mode === 'off') return null

  const bloom = new EffectComposer(renderer)
  bloom.renderToScreen = false
  const source = new SavePass()
  const { strength, radius, threshold } = config.bloom
  const blur = new UnrealBloomPass(new THREE.Vector2(1, 1), strength, radius, threshold)
  const renderScene = () => new RenderPass(scene, camera, null, new THREE.Color(0), 0)
  bloom.addPass(renderScene())
  bloom.addPass(source)
  bloom.addPass(blur)
  bloom.addPass(
    shaderPass(
      {
        tDiffuse: new THREE.Uniform(null),
        base: new THREE.Uniform(source.renderTarget.texture),
      },
      /* glsl */ `
        uniform sampler2D tDiffuse;
        uniform sampler2D base;
        void main() {
          // Non-premultiplied additive blending adds src * src.a to all
          // four channels. Recover the original glow using delta.a = src.a².
          vec4 delta = max(texture2D(tDiffuse, vUv) - texture2D(base, vUv), vec4(0.0));
          vec3 glow = delta.a > 0.0 ? delta.rgb / sqrt(delta.a) : vec3(0.0);
          gl_FragColor = vec4(glow, 1.0);
        }
      `,
    ),
  )

  const shared = {
    glow: new THREE.Uniform(bloom.readBuffer.texture),
    exposure: new THREE.Uniform(config.exposure),
    toneMapMode: new THREE.Uniform(toneMapModes[config.toneMap]),
  }
  const foreground = new EffectComposer(renderer)
  const coverage = new SavePass()
  foreground.addPass(renderScene())
  foreground.addPass(coverage)
  foreground.addPass(
    shaderPass(
      { ...shared, tDiffuse: new THREE.Uniform(null) },
      /* glsl */ `
        uniform sampler2D tDiffuse;
        uniform sampler2D glow;
        ${toneMapping}
        void main() {
          vec4 base = texture2D(tDiffuse, vUv);
          gl_FragColor = vec4(mapColor(base.rgb + texture2D(glow, vUv).rgb), base.a);
        }
      `,
    ),
  )
  foreground.addPass(outputPass(THREE.NormalBlending))

  // The sky is drawn outside postprocessing. Add only the uncovered glow over it.
  const overlay = new EffectComposer(renderer)
  overlay.addPass(
    shaderPass(
      { ...shared, coverage: new THREE.Uniform(coverage.renderTarget.texture) },
      /* glsl */ `
        uniform sampler2D coverage;
        uniform sampler2D glow;
        ${toneMapping}
        void main() {
          float weight = 1.0 - texture2D(coverage, vUv).a;
          gl_FragColor = vec4(mapColor(texture2D(glow, vUv).rgb) * weight, 1.0);
        }
      `,
    ),
  )
  overlay.addPass(outputPass(THREE.AdditiveBlending))

  const composers = [bloom, foreground, overlay]
  let resolutionScale = config.bloom.resolutionScale
  const size = new THREE.Vector2()
  function resizeBlur() {
    renderer.getDrawingBufferSize(size)
    const scale = THREE.MathUtils.clamp(resolutionScale, 0.1, 1)
    blur.setSize(Math.max(1, Math.floor(size.x * scale)), Math.max(1, Math.floor(size.y * scale)))
  }

  return {
    render() {
      if (config.mode === 'sunIsolated') {
        const mask = camera.layers.mask
        const background = scene.background
        try {
          camera.layers.set(STAR_BLOOM_LAYER)
          scene.background = null
          bloom.render()
        } finally {
          camera.layers.mask = mask
          scene.background = background
        }
      } else bloom.render()

      // The extraction pass swaps the composer's buffers every frame.
      shared.glow.value = bloom.readBuffer.texture
      foreground.render()
      overlay.render()
    },
    resize(width: number, height: number) {
      for (const composer of composers) {
        composer.setPixelRatio(renderer.getPixelRatio())
        composer.setSize(width, height)
      }
      resizeBlur()
    },
    update(next: StarPostprocessUpdate) {
      if (next.exposure != null && Number.isFinite(next.exposure)) shared.exposure.value = next.exposure
      if (next.toneMap) shared.toneMapMode.value = toneMapModes[next.toneMap]
      if (!next.bloom) return
      const { threshold, strength, radius, resolutionScale: scale } = next.bloom
      if (threshold != null) blur.threshold = threshold
      if (strength != null) blur.strength = strength
      if (radius != null) blur.radius = radius
      if (scale != null && scale !== resolutionScale) {
        resolutionScale = scale
        resizeBlur()
      }
    },
    dispose() {
      // Composer owns its buffers and copy pass. Each added pass owns its material.
      for (const composer of composers) {
        for (const pass of composer.passes) pass.dispose()
        composer.dispose()
      }
    },
  }
}
