import * as THREE from 'three'
import { EffectComposer } from 'three/examples/jsm/postprocessing/EffectComposer.js'
import { OutputPass } from 'three/examples/jsm/postprocessing/OutputPass.js'
import { RenderPass } from 'three/examples/jsm/postprocessing/RenderPass.js'
import { SavePass } from 'three/examples/jsm/postprocessing/SavePass.js'
import { ShaderPass } from 'three/examples/jsm/postprocessing/ShaderPass.js'
import { UnrealBloomPass } from 'three/examples/jsm/postprocessing/UnrealBloomPass.js'
import { RADIANCE_LAYER, STAR_BLOOM_LAYER } from '../renderLayers.js'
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

// Keep the ordinary scene's depth. Compose this layer's opaque and premultiplied
// surfaces in one half-float buffer, reusing the existing target after SavePass.
class RadiancePass extends RenderPass {
  override render(...args: Parameters<RenderPass['render']>) {
    const [renderer, , buffer] = args
    const mask = this.camera.layers.mask
    const color = renderer.getClearColor(new THREE.Color())
    const alpha = renderer.getClearAlpha()
    try {
      this.camera.layers.set(RADIANCE_LAYER)
      renderer.setRenderTarget(buffer)
      renderer.setClearColor(0, 0)
      renderer.clear(true, false, false)
      super.render(...args)
    } finally {
      renderer.setClearColor(color, alpha)
      this.camera.layers.mask = mask
    }
  }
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
  const radiance = new RadiancePass(scene, camera)
  radiance.clear = false
  foreground.addPass(radiance)
  const behind = new THREE.Uniform(coverage.renderTarget.texture)
  const sky = new THREE.Uniform<THREE.FramebufferTexture | null>(null)
  const origin = new THREE.Vector2()
  const frustum = new THREE.Frustum()
  const projection = new THREE.Matrix4()
  function hasRadiance() {
    if (!camera.layers.isEnabled(RADIANCE_LAYER)) return false
    frustum.setFromProjectionMatrix(projection.multiplyMatrices(camera.projectionMatrix, camera.matrixWorldInverse))
    let visible = false
    scene.traverseVisible((object) => {
      if (!visible && object.layers.isEnabled(RADIANCE_LAYER) && object instanceof THREE.Mesh)
        visible = !object.frustumCulled || frustum.intersectsObject(object)
    })
    return visible
  }
  const separate = new THREE.Uniform(false)
  foreground.addPass(
    shaderPass(
      { ...shared, behind, separate, sky, tDiffuse: new THREE.Uniform(null) },
      /* glsl */ `
        uniform sampler2D tDiffuse;
        uniform sampler2D glow;
        uniform sampler2D behind;
        uniform sampler2D sky;
        uniform bool separate;
        ${toneMapping}
        void main() {
          vec4 base = texture2D(tDiffuse, vUv);
          if(separate) {
            vec4 old=texture2D(behind,vUv);
            if(base.a>0.) {
              // Invert the nominal 1.5-exposure view once, after transmission.
              vec3 y=max(base.rgb,vec3(0.));
              vec3 h=max(y-.94,0.);
              y=min(y,vec3(.94))+.06*(1.-exp(-h/.06));
              vec3 a=2.51-2.43*y, b=.03-.59*y;
              vec3 x=(sqrt(b*b+.56*a*y)-b)/(3.*a);
              // Composite starlight once in linear display space. The sky
              // has its own exposure, so it stays outside the film curve.
              vec3 encoded = texture2D(sky,vUv).rgb;
              vec3 bg = mix(pow((encoded+.055)/1.055,vec3(2.4)),encoded/12.92,vec3(lessThanEqual(encoded,vec3(.04045))));
              vec3 combined=(toneMapMode==0?base.rgb:x)+old.rgb*(1.-base.a);
              vec3 source=mapColor(combined+texture2D(glow,vUv).rgb);
              gl_FragColor=vec4(source+bg*(1.-base.a)*(1.-old.a),1.);
              return;
            }
            base=old;
          }
          gl_FragColor = vec4(mapColor(base.rgb + texture2D(glow, vUv).rgb), base.a);
        }
      `,
    ),
  )
  const display = outputPass(THREE.NormalBlending)
  display.needsSwap = false
  foreground.addPass(display)

  // The sky is drawn outside postprocessing. Add only the uncovered glow over it.
  const resolved = new THREE.Uniform(foreground.writeBuffer.texture)
  const overlay = new EffectComposer(renderer)
  overlay.addPass(
    shaderPass(
      { ...shared, resolved },
      /* glsl */ `
        uniform sampler2D resolved;
        uniform sampler2D glow;
        ${toneMapping}
        void main() {
          float alpha=texture2D(resolved,vUv).a;
          float weight=1.-alpha;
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
      radiance.enabled = separate.value = hasRadiance()
      if (separate.value) {
        renderer.getDrawingBufferSize(size)
        if (sky.value?.image.width !== size.x || sky.value.image.height !== size.y) {
          sky.value?.dispose()
          sky.value = new THREE.FramebufferTexture(size.x, size.y)
        }
        renderer.copyFramebufferToTexture(origin, sky.value)
      }
      const mask = camera.layers.mask
      try {
        camera.layers.disable(RADIANCE_LAYER)
        foreground.render()
        resolved.value = foreground.readBuffer.texture
      } finally {
        camera.layers.mask = mask
      }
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
      sky.value?.dispose()
      // Composer owns its buffers and copy pass. Each added pass owns its material.
      for (const composer of composers) {
        for (const pass of composer.passes) pass.dispose()
        composer.dispose()
      }
    },
  }
}
