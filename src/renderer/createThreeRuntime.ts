import * as THREE from 'three'
import {
  createStarPostprocessing,
  type StarPostprocessConfig,
  type StarPostprocessUpdate,
} from './createStarPostprocessing.js'
import { CameraController, type CameraControllerState, type OrbitUp } from '../controls/CameraController.js'
import type { ProceduralSky } from '../scene/SceneModel.js'
import { createSelectionOverlay, type SelectionOverlay } from '../scene/SelectionOverlay.js'
import { createSkydome } from '../scene/Skydome.js'
import { createStarfield, type StarfieldHandle } from '../scene/Starfield.js'
import type { BodyRef } from '../spice/types.js'
import { createOpticalFocus } from './opticalFocus.js'
import { createDrawingBufferResizeSubscription } from './drawingBufferResizeSubscription.js'
import type { RenderHudStats } from './RenderHud.js'

export type ThreeRuntime = {
  renderer: THREE.WebGLRenderer
  scene: THREE.Scene
  camera: THREE.PerspectiveCamera
  controller: CameraController

  selectionOverlay?: SelectionOverlay

  beginFocus: () => void
  renderOnce: (timeMs?: number) => void
  invalidate: () => void
  resize: () => void

  setBeforeRender: (fn: () => void) => void
  setAfterRender: (fn: ((args: { nowMs: number }) => void) | null) => void
  setOnDrawingBufferResize: (fn: ((bufferSize: { width: number; height: number }) => void) | null) => void

  updateSky: (opts: { animatedSky: boolean; twinkleEnabled: boolean; isE2e: boolean }) => void
  updateStarPostprocess: (next: StarPostprocessUpdate) => void
  dispose: () => void
}

/**
 * Create the Three.js runtime (renderer + scenes + camera controller + postprocessing).
 */
export function createThreeRuntime(args: {
  canvas: HTMLCanvasElement
  container: HTMLDivElement
  isE2e: boolean
  enableLogDepth: boolean

  sky: ProceduralSky
  animatedSky: boolean
  twinkleEnabled: boolean

  starPostprocess: StarPostprocessConfig

  /** Keep invalidate behavior in sync with the sky animation RAF loop. */
  skyAnimationActiveRef: { current: boolean }

  orbitUp?: OrbitUp
  initialFocusBody: BodyRef
  initialCameraFovDeg: number
  getHomePresetState: (focusBody: BodyRef) => CameraControllerState | null

  /**
   * HUD accessors are read during render, so expose them via a getter to avoid
   * accidentally capturing stale values in closures.
   */
  hud?: () => {
    /** Read latest HUD enabled state. */
    enabled: () => boolean

    /** Used for HUD display only. */
    getFocusBodyLabel: () => string

    setStats: (next: RenderHudStats) => void
  }
}): ThreeRuntime {
  const {
    canvas,
    container,
    isE2e,
    enableLogDepth,
    sky,
    skyAnimationActiveRef,
    orbitUp = 'z',
    initialFocusBody,
    initialCameraFovDeg,
    getHomePresetState,
  } = args

  let disposed = false

  let scheduledFrame: number | null = null
  let scheduledResizeFrame: number | null = null
  let scheduledPrimeResizeFrame: number | null = null

  let lastResizeKey: string | null = null

  const drawingBufferSize = new THREE.Vector2()

  const renderer = new THREE.WebGLRenderer({
    canvas,
    antialias: !isE2e,
    powerPreference: 'high-performance',
    logarithmicDepthBuffer: enableLogDepth,
  })

  // We render the background first, then draw the postprocessed foreground
  // over it. Disable implicit clears so nothing can accidentally wipe the
  // background when the composer renders to screen.
  renderer.autoClear = false

  // Keep e2e snapshots stable by not depending on deviceScaleFactor.
  renderer.setPixelRatio(isE2e ? 1 : Math.min(window.devicePixelRatio, 2))
  renderer.outputColorSpace = THREE.SRGBColorSpace
  renderer.toneMapping = THREE.NoToneMapping

  const CLEAR_COLOR = new THREE.Color('#0f131a')

  // Foreground scene: planets, star, orbits, interactions, etc.
  const scene = new THREE.Scene()
  // Keep background fully owned by `bgScene`.
  scene.background = null

  // Background scene: starfield + skydome (must be outside the post chain).
  const bgScene = new THREE.Scene()
  bgScene.background = null

  // NOTE: With `kmToWorld = 1e-6`, outer planets can be several thousand
  // world units away. Keep the far plane large enough so we can render the
  // full default scene (through Neptune).
  const DEFAULT_NEAR = 0.01
  // Avoid ridiculous near/far ratios that can destroy depth precision.
  // This only matters when users zoom extremely close.
  const MIN_NEAR = 1e-5
  // Keep the near plane well in front of the camera, but small enough that
  // small-body auto-focus (e.g. the Moon) doesn't clip.
  const NEAR_RADIUS_FRACTION = 0.1 // radius / 10

  const camera = new THREE.PerspectiveCamera(initialCameraFovDeg, 1, DEFAULT_NEAR, 10_000)

  if (orbitUp === 'z') camera.up.set(0, 0, 1)
  camera.position.set(2.2, 1.4, 2.2)
  camera.lookAt(0, 0, 0)

  // If we have a home preset for the initial focus body, start there.
  const initialHomePreset = getHomePresetState(initialFocusBody)
  const controller = initialHomePreset
    ? new CameraController(initialHomePreset, { orbitUp })
    : CameraController.fromCamera(camera, undefined, orbitUp)

  if (initialHomePreset) {
    controller.applyToCamera(camera)
  }

  const syncCameraClipping = () => {
    // When zooming/focusing on very small bodies, the orbit radius can dip
    // below the default near plane. If `near > (cameraDistance - bodyRadius)`
    // the body will clip and it feels like we "zoomed inside".
    const desiredNear = Math.max(
      controller.radius * 1e-5,
      Math.min(DEFAULT_NEAR, Math.max(MIN_NEAR, controller.radius * NEAR_RADIUS_FRACTION)),
    )
    // At Neptune, bodies across the system can be another 9,000 units away.
    const desiredFar = 10_000 + Math.max(0, controller.radius - 500)

    // Only touch the projection matrix when clipping changes.
    if (Math.abs(camera.near - desiredNear) > 1e-9 || camera.far !== desiredFar) {
      camera.far = desiredFar
      camera.near = desiredNear
      camera.updateProjectionMatrix()
    }
  }

  let afterRender: ((args: { nowMs: number }) => void) | null = null
  const drawingBufferResize = createDrawingBufferResizeSubscription()

  // Sky / background elements (owned by this runtime)
  let starfield: StarfieldHandle | null = null
  let skydome: ReturnType<typeof createSkydome> | null = null
  let skyState: { animatedSky: boolean; twinkleEnabled: boolean; isE2e: boolean } | null = null

  // Selection overlay (interactive-only)
  const selectionOverlay = !isE2e
    ? createSelectionOverlay({
        // ResizeObserver work is throttled to RAF; prime a best-effort
        // initial resolution so the overlay's first paint has correct line
        // widths.
        initialResolution: (() => {
          const width = container.clientWidth
          const height = container.clientHeight
          if (width <= 0 || height <= 0) return undefined

          const pixelRatio = Math.min(window.devicePixelRatio, 2)
          return {
            widthPx: Math.max(1, Math.floor(width * pixelRatio)),
            heightPx: Math.max(1, Math.floor(height * pixelRatio)),
          }
        })(),
      })
    : undefined
  if (selectionOverlay) scene.add(selectionOverlay.object)

  const ensureSky = (opts: { animatedSky: boolean; twinkleEnabled: boolean; isE2e: boolean }) => {
    if (
      skyState &&
      skyState.animatedSky === opts.animatedSky &&
      skyState.twinkleEnabled === opts.twinkleEnabled &&
      skyState.isE2e === opts.isE2e
    ) {
      return
    }

    // Keep e2e snapshots stable: no starfield / skydome at all.
    const shouldHaveStarfield = !opts.isE2e
    const shouldHaveSkydome = opts.animatedSky && !opts.isE2e

    // Starfield is present in interactive mode; only recreate when twinkle toggles.
    if (!shouldHaveStarfield) {
      if (starfield) {
        bgScene.remove(starfield.object)
        starfield.dispose()
        starfield = null
      }
    } else if (!starfield || !skyState || skyState.twinkleEnabled !== opts.twinkleEnabled) {
      if (starfield) {
        bgScene.remove(starfield.object)
        starfield.dispose()
      }

      starfield = createStarfield({ ...sky, twinkle: opts.twinkleEnabled })
      bgScene.add(starfield.object)
      starfield.syncToCamera(camera)
    }

    if (skydome && !shouldHaveSkydome) {
      bgScene.remove(skydome.object)
      skydome.dispose()
      skydome = null
    } else if (!skydome && shouldHaveSkydome) {
      skydome = createSkydome(sky)
      bgScene.add(skydome.object)
      skydome.syncToCamera(camera)
    }

    skyState = opts
  }

  ensureSky({ animatedSky: args.animatedSky, twinkleEnabled: args.twinkleEnabled, isE2e })

  const postprocessing = createStarPostprocessing(renderer, scene, camera, args.starPostprocess)

  // For FPS calculation
  let lastFrameTimeMs = performance.now()
  let lastHudUpdateMs = 0
  const hudUpdateIntervalMs = 150 // ~6-7 Hz
  const fpsBuffer: number[] = []

  let focus = isE2e ? null : createOpticalFocus(canvas)
  let beforeRender: (() => void) | undefined
  const renderOnce = (timeMs?: number) => {
    if (disposed) return

    syncCameraClipping()
    beforeRender?.()

    const nowMs = timeMs ?? performance.now()
    const timeSec = nowMs * 0.001

    if (focus) {
      const lens = focus.sample()
      if (lens.animate) invalidate()
      if (lens.finished) focus = null
    }
    starfield?.update?.(timeSec)
    starfield?.syncToCamera(camera)

    selectionOverlay?.syncToCamera({ camera, nowMs, viewportHeightPx: container.clientHeight })

    skydome?.syncToCamera(camera)
    skydome?.setTimeSeconds(timeSec)

    // Clear once per frame (then draw bg + fg). We intentionally clear to an
    // opaque color even though the post chain uses alpha for compositing.
    renderer.setRenderTarget(null)
    renderer.setClearColor(CLEAR_COLOR, 1)
    renderer.clear(true, true, true)

    // Background first (outside postprocessing).
    if (starfield || skydome) {
      renderer.render(bgScene, camera)
    }

    // Foreground should not be depth-tested against the background.
    renderer.clearDepth()

    if (postprocessing) postprocessing.render()
    else renderer.render(scene, camera)

    afterRender?.({ nowMs })

    const hud = args.hud?.()

    // Update HUD stats after render (only when HUD is enabled)
    if (hud?.enabled()) {
      const deltaMs = nowMs - lastFrameTimeMs
      if (deltaMs > 0) {
        const instantFps = 1000 / deltaMs
        fpsBuffer.push(instantFps)
        if (fpsBuffer.length > 20) fpsBuffer.shift()
      }
      lastFrameTimeMs = nowMs

      // Throttle React state updates
      if (nowMs - lastHudUpdateMs >= hudUpdateIntervalMs) {
        lastHudUpdateMs = nowMs

        const smoothedFps = fpsBuffer.length > 0 ? fpsBuffer.reduce((a, b) => a + b, 0) / fpsBuffer.length : 0

        let meshCount = 0
        let lineCount = 0
        let pointsCount = 0
        scene.traverseVisible((obj) => {
          if (obj instanceof THREE.Mesh) meshCount++
          else if (obj instanceof THREE.Line) lineCount++
          else if (obj instanceof THREE.Points) pointsCount++
        })

        const info = renderer.info
        hud.setStats({
          fps: smoothedFps,
          drawCalls: info.render.calls,
          triangles: info.render.triangles,
          lines: info.render.lines,
          points: info.render.points,
          geometries: info.memory.geometries,
          textures: info.memory.textures,
          meshCount,
          lineCount,
          pointsCount,
          cameraPosition: camera.position.clone(),
          cameraQuaternion: camera.quaternion.clone(),
          cameraEuler: new THREE.Euler().setFromQuaternion(camera.quaternion, 'XYZ'),
          targetDistance: controller.radius,
          focusBody: hud.getFocusBodyLabel(),
        })
      }
    }
  }

  const invalidate = () => {
    if (disposed) return

    // When sky animation is enabled, we have a dedicated RAF loop.
    if (skyAnimationActiveRef.current) return
    if (scheduledFrame != null) return

    scheduledFrame = window.requestAnimationFrame((t) => {
      scheduledFrame = null
      renderOnce(t)
    })
  }

  const resize = () => {
    const width = container.clientWidth
    const height = container.clientHeight
    if (width <= 0 || height <= 0) return

    const nextPixelRatio = isE2e ? 1 : Math.min(window.devicePixelRatio, 2)

    // Avoid repeating expensive resize work when the observable inputs haven't
    // changed (e.g. init-time prime + ResizeObserver fire in the same layout).
    //
    // Contract: if you change resize logic, ensure `resizeKey` includes *all*
    // inputs that affect resize work.
    // - container size (`clientWidth`/`clientHeight`)
    // - effective pixel ratio (incl `isE2e` clamping)
    const resizeKey = `${width}x${height}@${nextPixelRatio}`
    if (resizeKey === lastResizeKey) return
    lastResizeKey = resizeKey

    renderer.setPixelRatio(nextPixelRatio)
    renderer.setSize(width, height, false)

    postprocessing?.resize(width, height)

    camera.aspect = width / height
    camera.updateProjectionMatrix()

    const buffer = renderer.getDrawingBufferSize(drawingBufferSize)

    selectionOverlay?.setResolution(buffer.x, buffer.y)

    drawingBufferResize.emit(buffer.x, buffer.y)
  }

  const updateStarPostprocess = (next: StarPostprocessUpdate) => {
    if (disposed) return

    postprocessing?.update(next)
    invalidate()
  }

  const onResize = () => {
    if (disposed) return

    const width = container.clientWidth
    const height = container.clientHeight
    if (width <= 0 || height <= 0) return

    resize()
    invalidate()
  }

  // Throttle ResizeObserver events to at most one resize per frame.
  const onResizeObserved = () => {
    if (disposed) return
    if (scheduledResizeFrame != null) return

    scheduledResizeFrame = window.requestAnimationFrame(() => {
      scheduledResizeFrame = null
      onResize()
    })
  }

  const resizeObserver = new ResizeObserver(onResizeObserved)
  resizeObserver.observe(container)

  // Prime drawing-buffer-dependent state so the first render has correct
  // sizes (camera aspect, SelectionOverlay line material resolution, bloom
  // render targets, etc.).
  scheduledPrimeResizeFrame = window.requestAnimationFrame(() => {
    scheduledPrimeResizeFrame = null
    onResize()
  })

  const dispose = () => {
    if (disposed) return
    disposed = true

    if (scheduledFrame != null) {
      window.cancelAnimationFrame(scheduledFrame)
      scheduledFrame = null
    }

    if (scheduledResizeFrame != null) {
      window.cancelAnimationFrame(scheduledResizeFrame)
      scheduledResizeFrame = null
    }

    if (scheduledPrimeResizeFrame != null) {
      window.cancelAnimationFrame(scheduledPrimeResizeFrame)
      scheduledPrimeResizeFrame = null
    }

    resizeObserver.disconnect()

    if (starfield) {
      bgScene.remove(starfield.object)
      starfield.dispose()
      starfield = null
    }

    if (skydome) {
      bgScene.remove(skydome.object)
      skydome.dispose()
      skydome = null
    }

    if (selectionOverlay) {
      scene.remove(selectionOverlay.object)
      selectionOverlay.dispose()
    }

    beforeRender = undefined
    afterRender = null
    drawingBufferResize.set(null)

    focus?.clear()
    postprocessing?.dispose()
    renderer.dispose()
  }

  return {
    renderer,
    scene,
    camera,
    controller,
    selectionOverlay,

    beginFocus() {
      if (!focus) return
      focus.begin()
      invalidate()
    },
    renderOnce,
    invalidate,
    resize,

    setBeforeRender: (fn) => {
      beforeRender = fn
    },
    setAfterRender: (fn) => {
      afterRender = fn
    },

    setOnDrawingBufferResize: (fn) => {
      drawingBufferResize.set(fn)
    },

    updateSky: (opts) => {
      ensureSky(opts)
      invalidate()
    },

    updateStarPostprocess,

    dispose,
  }
}
