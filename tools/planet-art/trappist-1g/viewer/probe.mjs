/* global window, WebGLRenderingContext, WebGL2RenderingContext, HTMLImageElement, URL, performance, queueMicrotask */
// Adapted from tools/planet-art/trappist-1d/scene-probe.mjs. Select g's physical radius.
// Browser-side observation only. No shader or app source edits, no changes
// to WebGL arguments. Capture submitted values, including the real fade factors.
export function watchGraphics(captureFirstFrame = false) {
  const watch = (window.__combReview = { frames: 0, alphas: [], geometries: [], textures: [], post: {} })
  const names = new WeakMap()
  const states = new WeakMap()
  const active = new WeakMap()
  const tracked = new Set([
    'modelViewMatrix',
    'viewMatrix',
    'projectionMatrix',
    'uSunDirWorld',
    'normalScale',
    'uNightAlbedo',
    'uTerminatorTwilight',
    'uTwilightBelowHorizon',
    'exposure',
    'toneMapMode',
    'bloomStrength',
    'diffuse',
    'detail_map',
    'detail_normalMap',
    'detail_roughnessMap',
  ])
  let lastBlend = ''
  for (const proto of [WebGLRenderingContext.prototype, WebGL2RenderingContext.prototype]) {
    const wrap = (method, after) => {
      if (!Object.hasOwn(proto, method)) return
      const original = proto[method]
      proto[method] = function (...args) {
        const result = original.apply(this, args)
        after(this, args, result)
        return result
      }
    }
    wrap('useProgram', (gl, [program]) => {
      if (!program) return
      if (!states.has(program)) states.set(program, {})
      active.set(gl, states.get(program))
    })
    wrap('getUniformLocation', (_gl, [, name], location) => {
      if (location && tracked.has(name)) names.set(location, name)
    })
    for (const type of ['1f', '1i', '2f', '3f', '2fv', '3fv', 'Matrix4fv']) {
      wrap('uniform' + type, (gl, [location, ...args]) => {
        const name = names.get(location)
        if (!name) return
        const state = active.get(gl)
        if (!state) return
        const value = type.endsWith('v')
          ? Array.from(type === 'Matrix4fv' ? args[1] : args[0])
          : args.length === 1
            ? args[0]
            : args
        state[name] = value
        if (['exposure', 'toneMapMode', 'bloomStrength'].includes(name)) watch.post[name] = value
      })
    }
    wrap('bufferData', (gl, [target, data]) => {
      // Three r160 builds each high-detail sphere as 97 × 49 vertex entries.
      // The u=0.25 vertex on the middle row is the atlas 90° W meridian.
      if (target !== gl.ARRAY_BUFFER || !(data instanceof Float32Array) || data.length !== 97 * 49 * 3) return
      const offset = (24 * 97 + 24) * 3
      if (Math.abs(data[offset + 2]) > 1e-4 || Math.abs(data[2] - 1) > 1e-4) return
      const lon = Math.round(((Math.atan2(data[offset + 1], data[offset]) * 180) / Math.PI) * 1e5) / 1e5
      if (!watch.geometries.includes(lon)) watch.geometries.push(lon)
    })
    const upload = (_gl, args) => {
      const image = args.at(-1)
      if (!(image instanceof HTMLImageElement) || !image.src.includes('trappist-1g-')) return
      const url = new URL(image.src).pathname
      if (!watch.textures.some((t) => t.url === url))
        watch.textures.push({ url, width: image.naturalWidth, height: image.naturalHeight })
    }
    wrap('texImage2D', upload)
    wrap('texSubImage2D', upload)
    wrap('drawElements', (gl, [, count]) => {
      if (count !== 96 * 47 * 6) return
      const state = active.get(gl)
      const m = state?.modelViewMatrix
      if (
        !m ||
        Math.abs(Math.hypot(...m.slice(0, 3)) - 0.007204) > 1e-6 ||
        Math.hypot(m[12], m[13]) > 1e-6 ||
        -m[14] > 0.1
      )
        return
      watch.last = { ...state }
      watch.frames++
      if (captureFirstFrame && !watch.first && gl.canvas.classList.contains('sceneCanvas')) {
        // Run between the draw stack and browser compositing. Capture the first
        // frame in which g occupies the restored camera, before the controls overlay.
        watch.first = {
          atMs: performance.now(),
          blend: [state.detail_map, state.detail_normalMap, state.detail_roughnessMap],
          filter: gl.canvas.style.filter,
          textures: watch.textures.slice(),
        }
        queueMicrotask(() => {
          window.__firstCombCanvas = gl.canvas.toDataURL('image/png')
        })
      }
      if (typeof state.detail_map === 'number') {
        const blend = [state.detail_map, state.detail_normalMap ?? 1, state.detail_roughnessMap ?? 1]
        if (String(blend) !== lastBlend) {
          watch.alphas.push({ atMs: Math.round(performance.now()), blend })
          lastBlend = String(blend)
        }
      }
    })
  }
}

export function readPose(watch) {
  // Column-major transforms sent to the shader. Recover the camera's position,
  // +Z direction and light vector in the actual body frame after SPICE rotation.
  const { modelViewMatrix: m, viewMatrix: v, projectionMatrix: p, uSunDirWorld: sun } = watch.last
  const radius = Math.hypot(...m.slice(0, 3))
  const inBody = (vec) => [0, 4, 8].map((i) => (vec[0] * m[i] + vec[1] * m[i + 1] + vec[2] * m[i + 2]) / radius)
  const vSun = [0, 1, 2].map((i) => v[i] * sun[0] + v[i + 4] * sun[1] + v[i + 8] * sun[2])
  const star = inBody(vSun),
    camera = inBody([0, 0, 1])
  const deg = 180 / Math.PI
  const lon = (x) => Math.atan2(x[1], x[0]) * deg
  const lat = (x) => Math.atan2(x[2], Math.hypot(x[0], x[1])) * deg
  return {
    focusLonDeg: lon(camera),
    focusLatDeg: lat(camera),
    substellarLonDeg: lon(star),
    substellarLatDeg: lat(star),
    phaseDeg: Math.atan2(Math.hypot(vSun[0], vSun[1]), vSun[2]) * deg,
    lightRight: vSun[0] > 0,
    northUp: m[9] / radius,
    cameraKm: -m[14] * 1e6,
    radiusKm: radius * 1e6,
    fractionOfHeight: (p[5] * radius) / Math.sqrt(m[14] * m[14] - radius * radius),
    fovDeg: 2 * Math.atan(1 / p[5]) * deg,
  }
}
