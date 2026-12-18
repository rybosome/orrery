import * as THREE from 'three'
import type { SpiceAsync, StateVector } from '@rybosome/tspice'

import { faceStarPose } from '../../controls/physicalScale.js'
import type { SceneInteractions } from '../../interaction/installSceneInteractions.js'
import { normalizeColorHex } from '../../normalizeColorHex.js'
import { computeOrbitAnglesToKeepPointInView, isDirectionWithinFov } from '../../controls/sunFocus.js'
import { createSpiceClient } from '../../spice/createSpiceClient.js'
import type { EtSeconds, Mat3, Vec3Km } from '../../spice/types.js'
import { createBodyMesh } from '../BodyMesh.js'
import { RADIANCE_LAYER, STAR_BLOOM_LAYER } from '../../renderLayers.js'
import { computeBodyRadiusWorld } from '../bodyScaling.js'
import { createFrameAxes, mat3ToMatrix4 } from '../FrameAxes.js'
import { OrbitPaths } from '../orbits/OrbitPaths.js'
import { rebasePositionKm } from '../precision.js'
import type { SceneDefinition } from '../../scenes/sceneDefinition.js'
import { LabelOverlay, type LabelBody, type LabelOverlayUpdateOptions } from '../../labels/LabelOverlay.js'
import type { TimeStore } from '../../time/timeStore.js'
import { computeViewerScrubRangeEt } from '../../time/viewerTimeBounds.js'
import { installTspiceViewerE2eApi } from '../../e2eHooks/index.js'
import type { CameraController, CameraControllerState } from '../../controls/CameraController.js'
import {
  bodyFixedFocusPose,
  daylightFocusPose,
  shouldAutoZoomOnFocusChange,
  surfaceViewDistance,
} from './focusAutoZoom.js'
import { createSceneResources } from './sceneResources.js'

export type SceneUiState = {
  etSec: EtSeconds
  focusBody: string
  showJ2000Axes: boolean
  showBodyFixedAxes: boolean
  cameraFovDeg: number
  sunScaleMultiplier: number
  planetScaleMultiplier: number

  orbitLineWidthPx: number
  orbitSamplesPerOrbit: number
  orbitMaxTotalPoints: number
  orbitPathsEnabled: boolean
  labelsEnabled: boolean
  labelOcclusionEnabled: boolean

  // Debug/temporary tuning knobs (ephemeral; intended for dialing in Earth appearance).
  ambientLightIntensity: number
  sunLightIntensity: number

  // Star emission settings keep their historical snapshot names.
  sunEmissiveIntensity: number
  sunEmissiveColor: string
}

export type Framing = 'faceStar' | 'surface'

export type SpiceSceneRuntime = {
  spice: SpiceAsync
  updateScene: (
    next: SceneUiState,
    options?: { required?: boolean; refocus?: boolean; framing?: Framing },
  ) => Promise<void>
  startBackgroundLoads: () => void
  afterRender: () => void
  onDrawingBufferResize: (bufferSize: { width: number; height: number }) => void
  dispose: () => void
  pickables: THREE.Mesh[]
}

type SpiceSceneRuntimeOptions = {
  definition: SceneDefinition
  initialFocusId: string
  isE2e: boolean
  initialEt: number | null
  timeStore: TimeStore
  signal: AbortSignal

  scene: THREE.Scene
  camera: THREE.PerspectiveCamera
  controller: CameraController
  container: HTMLDivElement

  /** Populated with body meshes for picking (shared with interaction + labels). */
  pickables: THREE.Mesh[]

  kmToWorld: number
  sunOcclusionMarginRad: number

  computeFocusRadius: (radiusWorld: number) => number

  cancelFocusTween: (() => void) | undefined
  focusOn: SceneInteractions['focusOn'] | undefined

  /** Called during auto-focus for non-home presets. */
  resetLookOffset: (() => void) | undefined

  /**
   * When set to a body id, the next focus change to that body will skip the
   * runtime's auto-zoom/home-preset camera overrides. This is consumed (cleared)
   * after the focus change is observed.
   */
  skipAutoZoomForNextFocusBodyRef?: { current: string | null }

  selectedBodyIdRef: { current: string | undefined }

  invalidate: () => void
}

/** Initialize SPICE and the scene objects, with cleanup on failure or cancellation. */
export async function initSpiceSceneRuntime(args: SpiceSceneRuntimeOptions): Promise<SpiceSceneRuntime> {
  const resources = createSceneResources(args.signal)
  try {
    return await buildSceneRuntime(args, resources)
  } catch (error) {
    resources.dispose()
    throw error
  }
}

async function buildSceneRuntime(
  args: SpiceSceneRuntimeOptions,
  resources: ReturnType<typeof createSceneResources>,
): Promise<SpiceSceneRuntime> {
  const {
    definition,
    isE2e,
    initialEt,
    timeStore,
    signal,
    scene,
    camera,
    controller,
    container,
    pickables,
    kmToWorld,
    sunOcclusionMarginRad,
    computeFocusRadius,
    cancelFocusTween,
    focusOn,
    resetLookOffset,
    skipAutoZoomForNextFocusBodyRef,
    selectedBodyIdRef,
    invalidate,
  } = args

  // Resource cleanup list
  const sceneObjects: THREE.Object3D[] = []
  const isDisposed = () => resources.disposed
  resources.add(() => {
    for (const object of sceneObjects) scene.remove(object)
    pickables.length = 0
  })
  signal.throwIfAborted()

  // Lighting (owned by the scene runtime)
  const ambient = new THREE.AmbientLight(0xffffff, definition.viewer.ambientLightIntensity)
  scene.add(ambient)
  sceneObjects.push(ambient)

  // A constant-intensity point source aligns standard materials with the
  // custom terminator shaders while keeping visual intensity scene-authored.
  const light = new THREE.PointLight(definition.primaryLight.color, definition.primaryLight.intensity, 0, 0)
  scene.add(light)
  sceneObjects.push(light)

  const { frame, observer } = definition.coordinates
  const starId = definition.primaryLight.bodyId
  const observerKey = String(observer)
  // Fetch the destination and light source while the worker loads its kernels.
  // Tiny ring strips can load immediately. Hold other surface maps until the
  // first positioned render, even when a resize draws the sky during startup.
  let startBackgroundLoads!: () => void
  const firstFrame = new Promise<void>((resolve) => {
    startBackgroundLoads = resolve
  })
  const bodies = definition.bodies.map((body) => {
    const bodyId = body.id

    const priority = isE2e || bodyId === args.initialFocusId || body.kind === 'star'
    const { mesh, dispose, ready, update, detail, detailExtentKm } = createBodyMesh({
      invalidate,
      bodyId,
      appearance: body.style.appearance,
      deferTexturesUntil: priority ? undefined : firstFrame,
      refine: !isE2e && bodyId === args.initialFocusId ? { firstFrame, invalidate } : undefined,
    })

    if (body.style.appearance.giantClouds?.maps.preview.beam) {
      camera.layers.enable(RADIANCE_LAYER)
      resources.add(() => camera.layers.disable(RADIANCE_LAYER))
    }
    mesh.userData.bodyId = bodyId
    // Store radiusKm for dynamic scale updates
    mesh.userData.radiusKm = body.style.radiusKm

    if (body.style.appearance.emission?.bloom) {
      mesh.layers.enable(STAR_BLOOM_LAYER)
    }

    sceneObjects.push(mesh)
    resources.add(dispose)

    const axes = !isE2e && body.bodyFixedFrame ? createFrameAxes({ sizeWorld: 0.45, opacity: 0.9 }) : undefined

    if (axes) {
      axes.object.visible = false
      sceneObjects.push(axes.object)
      resources.add(axes.dispose)
      scene.add(axes.object)
    }

    return {
      body: body.body,
      bodyId,
      label: body.style.label ?? body.id,
      kind: body.kind,
      emission: body.style.appearance.emission,
      bodyFixedFrame: body.bodyFixedFrame,
      focusLongitudeRad: body.focusLongitudeRad,
      daylightPhaseDeg: body.daylightPhaseDeg,
      outerRingRadiusRatio: body.style.appearance.rings?.outerRadiusRatio,
      // Keep scale, ephemerides and ring units tied to the mean radius.
      extentKm: body.style.appearance.figure?.equatorialRadiusKm ?? body.style.radiusKm,
      radiusKm: body.style.radiusKm,
      mesh,
      axes,
      update,
      detail,
      detailExtentKm,
      ready,
      priority,

      // Populated on-demand by the async SPICE update pipeline.
      lastState: undefined as StateVector | undefined,
      lastBodyFixedRotation: undefined as Mat3 | undefined,
    }
  })

  const bodiesById = new Map(bodies.map((body) => [body.bodyId, body]))
  const star = bodiesById.get(starId)
  const emitters = bodies.filter((b) => b.kind === 'star' && b.emission)

  const { spice: cachedSpice, dispose: disposeSpice } = await createSpiceClient(definition.kernelPack)

  resources.add(disposeSpice)
  signal.throwIfAborted()

  const bounds = await computeViewerScrubRangeEt({ spice: cachedSpice, time: definition.time })
  signal.throwIfAborted()
  timeStore.initializeBounds(bounds, initialEt ?? definition.time.initialEtSec)
  resources.add(installTspiceViewerE2eApi({ isE2e, spice: cachedSpice }))

  // Deterministic screenshot mode keeps its all-assets readiness contract.
  for (const body of bodies) {
    if (body.priority) continue
    void body.ready.then(() => {
      if (!isDisposed()) invalidate()
    })
  }
  await Promise.all(bodies.filter((body) => body.priority).map((body) => body.ready))
  signal.throwIfAborted()

  const guides = definition.bodies.flatMap((body) =>
    body.orbitGuide
      ? [
          {
            id: body.id,
            target: body.body,
            color: body.style.appearance.surface.color,
            ...body.orbitGuide,
          },
        ]
      : [],
  )
  const orbitPaths = new OrbitPaths({ spice: cachedSpice, kmToWorld, frame, bounds, guides, invalidate })
  const renderTargets = new Set(bodies.map((body) => String(body.body)))
  const hiddenCenterKeys = [...new Set(guides.map((guide) => String(guide.center)))].filter(
    (key) => key !== observerKey && !renderTargets.has(key),
  )
  let hiddenCenterSample: { etSec: EtSeconds; positions: Promise<Array<readonly [string, Vec3Km] | null>> } | undefined

  sceneObjects.push(orbitPaths.object)
  resources.add(() => orbitPaths.dispose())
  scene.add(orbitPaths.object)

  const j2000Axes = !isE2e ? createFrameAxes({ sizeWorld: 1.2, opacity: 0.9 }) : undefined
  if (j2000Axes) {
    j2000Axes.object.visible = false
    sceneObjects.push(j2000Axes.object)
    resources.add(j2000Axes.dispose)
    scene.add(j2000Axes.object)
  }

  // Label overlay (only in interactive mode)
  let labelOverlay: LabelOverlay | null = null
  if (!isE2e) {
    labelOverlay = new LabelOverlay({
      container,
      camera,
      kmToWorld,
    })

    resources.add(() => {
      labelOverlay?.dispose()
      labelOverlay = null
    })
  }

  let latestLabelOverlayOptions: LabelOverlayUpdateOptions | null = null

  // Sample the actual drawing buffer after camera changes, including paused orbits.
  // Deterministic screenshots stay on the complete startup set they waited for.
  const adaptive = isE2e ? [] : bodies.filter((body) => body.detail)
  const frustum = new THREE.Frustum()
  const projection = new THREE.Matrix4()
  const boundsWorld = new THREE.Sphere()
  const memory = (globalThis.navigator as (Navigator & { deviceMemory?: number }) | undefined)?.deviceMemory
  let drawingHeight = 0
  const afterRender = () => {
    if (adaptive.length && latestLabelOverlayOptions && drawingHeight > 0) {
      frustum.setFromProjectionMatrix(projection.multiplyMatrices(camera.projectionMatrix, camera.matrixWorldInverse))
      for (const { detail, bodyId, mesh, extentKm, radiusKm, detailExtentKm } of adaptive) {
        const radius = mesh.scale.x * (extentKm / radiusKm)
        // Close views of the rings can miss the globe entirely. Include the
        // sheet for culling while keeping the tier thresholds in globe pixels.
        boundsWorld.set(mesh.position, detailExtentKm ? mesh.scale.x * (detailExtentKm / radiusKm) : radius)
        let diameter = 0
        if (mesh.visible && mesh.parent && frustum.intersectsSphere(boundsWorld)) {
          const tangent = Math.sqrt(Math.max(0, camera.position.distanceToSquared(mesh.position) - radius * radius))
          diameter = tangent > 0 ? (drawingHeight * camera.projectionMatrix.elements[5] * radius) / tangent : Infinity
        }
        detail!.setView(diameter, latestLabelOverlayOptions.focusBodyId === bodyId, memory !== undefined && memory <= 2)
      }
    }
    if (labelOverlay && latestLabelOverlayOptions) {
      // Keep selection in sync even when simulation time is paused.
      labelOverlay.update({
        ...latestLabelOverlayOptions,
        selectedBodyId: selectedBodyIdRef.current,
      })
    }
  }

  const labelBodies: LabelBody[] = bodies.map((b) => ({
    id: b.bodyId,
    label: b.label,
    kind: b.kind,
    mesh: b.mesh,
    radiusKm: b.extentKm,
    oblate: b.extentKm > b.radiusKm,
    outerRingRadiusRatio: b.outerRingRadiusRatio,
  }))
  let lastAutoZoomFocusBody: string | undefined

  // ---------------------------------------------------------------------------
  // SPICE cache
  // ---------------------------------------------------------------------------
  // Cache the most recent "absolute" body states for the current ET, so:
  // - focus changes can be applied synchronously (important for e2e camera presets)
  // - we don't refetch the entire scene's state for UI-only updates
  let cachedEtSec: EtSeconds | undefined
  let spiceSampleToken = 0
  let sceneUpdateToken = 0

  const ensureSpiceSample = async (etSec: EtSeconds): Promise<void> => {
    if (cachedEtSec === etSec && bodies.every((b) => b.lastState)) return

    const token = ++spiceSampleToken

    const statePromises = bodies.map((b) =>
      cachedSpice.kit.getState({
        target: String(b.body),
        observer: observerKey,
        at: etSec,
        frame,
      }),
    )

    const rotationPromises = bodies.map((b) =>
      b.bodyFixedFrame
        ? cachedSpice.kit.frameTransform(b.bodyFixedFrame, frame, etSec).then((m) => m.toColMajor())
        : Promise.resolve(undefined),
    )

    const [states, rotations] = await Promise.all([Promise.all(statePromises), Promise.all(rotationPromises)])

    if (isDisposed()) return
    if (token !== spiceSampleToken) return

    cachedEtSec = etSec

    for (let i = 0; i < bodies.length; i++) {
      bodies[i]!.lastState = states[i]
      bodies[i]!.lastBodyFixedRotation = rotations[i]
    }
  }

  const centerPositions = new Map<string, Vec3Km>()
  const bodyVisibility = new Map<string, boolean>()

  const ORBIT_MIN_POINTS_PER_ORBIT = 32

  // Retain a requested composition if a newer playback sample supersedes this one.
  let request: { body: string; framing?: Framing } | undefined
  let resizeComposition: (() => void) | undefined
  const updateScene: SpiceSceneRuntime['updateScene'] = async (
    next,
    { required = false, refocus = false, framing: requested } = {},
  ) => {
    if (refocus) request = { body: next.focusBody, framing: requested }
    const token = ++sceneUpdateToken

    try {
      if (isDisposed()) return

      // Lighting knobs
      ambient.intensity = next.ambientLightIntensity
      light.intensity = next.sunLightIntensity

      // Preserve companion colors and relative emission as the primary glow changes.
      const intensity = THREE.MathUtils.clamp(next.sunEmissiveIntensity, 0, 50)
      for (const emitter of emitters) {
        const material = emitter.mesh.material
        if (emitter === star) {
          const color = normalizeColorHex(next.sunEmissiveColor)
          if (color) material.emissive.set(color)
          material.emissiveIntensity = intensity
        } else if (star?.emission?.intensity && emitter.emission) {
          material.emissiveIntensity = (intensity * emitter.emission.intensity) / star.emission.intensity
        }
      }

      // Only refetch SPICE if ET changes.
      if (cachedEtSec !== next.etSec || bodies.some((b) => !b.lastState)) {
        await ensureSpiceSample(next.etSec)
        if (isDisposed()) return
        if (token !== sceneUpdateToken) return
      }

      const reframe = request?.body === next.focusBody
      const framing = reframe ? request?.framing : undefined
      request = undefined
      const skipAutoZoomForFocusBody = skipAutoZoomForNextFocusBodyRef?.current ?? null

      const shouldSkipAutoZoomForFocusBody =
        skipAutoZoomForFocusBody != null &&
        String(skipAutoZoomForFocusBody) === String(next.focusBody) &&
        String(next.focusBody) !== String(lastAutoZoomFocusBody)

      // `shouldSkipAutoZoomForFocusBody` is meant to be a one-shot override.
      // Keep it mutually exclusive with any later auto-zoom + home-preset logic
      // so we don't accidentally override the caller-preserved radius.
      const shouldAutoZoomThisTick =
        !shouldSkipAutoZoomForFocusBody &&
        shouldAutoZoomOnFocusChange({
          isE2e,
          nextFocusBody: next.focusBody,
          lastAutoZoomFocusBody: reframe ? undefined : lastAutoZoomFocusBody,
          skipAutoZoomForFocusBody,
        })

      const homePreset = shouldAutoZoomThisTick ? definition.viewer.homePoses.get(next.focusBody) : undefined

      if (shouldAutoZoomThisTick || shouldSkipAutoZoomForFocusBody) resizeComposition = undefined
      if (shouldSkipAutoZoomForFocusBody) {
        cancelFocusTween?.()

        // Keep the caller-selected camera state, including free-look offsets,
        // but force the camera target to the rebased origin for the new focus body.
        focusOn?.(new THREE.Vector3(0, 0, 0), {
          radius: controller.radius,
          immediate: true,
        })

        lastAutoZoomFocusBody = next.focusBody
        if (skipAutoZoomForNextFocusBodyRef) skipAutoZoomForNextFocusBodyRef.current = null
      } else if (shouldAutoZoomThisTick) {
        cancelFocusTween?.()

        // Clear look offset when auto-focusing a new body.
        // Home presets supply their own look offset, so don't wipe it.
        if (!homePreset && framing !== 'faceStar') {
          resetLookOffset?.()
        }
      }

      const focusBodyMeta = bodiesById.get(next.focusBody)
      const focusPosKm = focusBodyMeta?.lastState?.position
      const starPosKm = star?.lastState?.position
      if (!focusPosKm || !starPosKm) throw new Error(`Scene position missing for "${next.focusBody}" or "${starId}"`)
      const sunDirKm = rebasePositionKm(starPosKm, focusPosKm)

      if (shouldAutoZoomThisTick) {
        const { orbitalNorth, initialFocusId } = definition.viewer
        const arrival =
          next.focusBody === initialFocusId &&
          focusBodyMeta?.kind !== 'star' &&
          next.planetScaleMultiplier === 1 &&
          next.sunScaleMultiplier === 1
        let compose: (() => CameraControllerState) | undefined
        if (focusBodyMeta && (framing === 'faceStar' || (!framing && arrival))) {
          // Sample once so a running clock never takes control away from the user.
          const direction = new THREE.Vector3(...sunDirKm)
          compose = () =>
            faceStarPose(
              direction,
              focusBodyMeta.extentKm * kmToWorld,
              orbitalNorth,
              next.cameraFovDeg,
              camera.aspect,
              controller.orbitUp,
              arrival ? homePreset : undefined,
            )
        } else if (!framing && focusBodyMeta?.daylightPhaseDeg != null) {
          // Use orbital north for plain spheres without a modeled spin.
          // Copy the pole for resize because the shared SPICE matrix is scratch-backed.
          const pole = focusBodyMeta.lastBodyFixedRotation
            ? new THREE.Vector3(0, 0, 1).transformDirection(mat3ToMatrix4(focusBodyMeta.lastBodyFixedRotation))
            : orbitalNorth
          const toStar = new THREE.Vector3(...sunDirKm)
          const phaseDeg = focusBodyMeta.daylightPhaseDeg
          const unit = kmToWorld * next.planetScaleMultiplier
          compose = () =>
            daylightFocusPose({
              toStar,
              pole,
              phaseDeg,
              radiusWorld: focusBodyMeta.extentKm * unit,
              ringRadiusWorld: focusBodyMeta.radiusKm * unit * (focusBodyMeta.outerRingRadiusRatio ?? 0),
              fovDeg: next.cameraFovDeg,
              aspect: camera.aspect,
              orbitUp: controller.orbitUp,
            })
        }
        const preset = compose?.() ?? homePreset
        if (preset) {
          if (framing && focusOn) focusOn(preset.target, { pose: preset })
          else {
            controller.restore(preset)
            controller.applyToCamera(camera)
          }
          if (compose) {
            let pose = preset
            resizeComposition = () => {
              // An untouched composition follows viewport rotation. Free cameras stay free.
              if (
                camera.fov !== next.cameraFovDeg ||
                !controller.target.equals(pose.target) ||
                (['radius', 'yaw', 'pitch', 'lookYaw', 'lookPitch', 'lookRoll'] as const).some(
                  (key) => controller[key] !== pose[key],
                )
              ) {
                resizeComposition = undefined
                return
              }
              pose = compose()
              controller.restore(pose)
              controller.applyToCamera(camera)
            }
          }

          lastAutoZoomFocusBody = next.focusBody
        } else {
          if (focusBodyMeta) {
            let radiusWorld = computeBodyRadiusWorld({
              radiusKm: focusBodyMeta.extentKm,
              kmToWorld,
              mode: 'true',
            })

            // Match the rendered size when auto-zooming.
            radiusWorld *= focusBodyMeta.kind === 'star' ? next.sunScaleMultiplier : next.planetScaleMultiplier

            let nextRadius = computeFocusRadius(radiusWorld)
            // Plain spheres have no body-fixed portrait. Keep them inside a narrow viewport.
            if (!focusBodyMeta.bodyFixedFrame) {
              nextRadius = Math.max(nextRadius, surfaceViewDistance(radiusWorld, next.cameraFovDeg, camera.aspect))
            }

            // Sample the requested meridian once on selection. Playback and
            // camera drags stay inertial, and restored snapshots retain their pose.
            const { focusLongitudeRad, lastBodyFixedRotation } = focusBodyMeta
            if (focusLongitudeRad != null && lastBodyFixedRotation) {
              nextRadius = THREE.MathUtils.clamp(
                surfaceViewDistance(radiusWorld, next.cameraFovDeg, camera.aspect),
                controller.minRadius,
                controller.maxRadius,
              )
              controller.restore(
                bodyFixedFocusPose(
                  mat3ToMatrix4(lastBodyFixedRotation),
                  focusLongitudeRad,
                  nextRadius,
                  controller.orbitUp,
                ),
              )
            } else if (focusBodyMeta.kind !== 'star') {
              // Otherwise bias the camera to keep the star in view.
              const sunPosOrbit = controller.toOrbitFrame(
                new THREE.Vector3(sunDirKm[0] * kmToWorld, sunDirKm[1] * kmToWorld, sunDirKm[2] * kmToWorld),
              )

              if (sunPosOrbit.lengthSq() > 1e-12) {
                const sunDir = sunPosOrbit.clone().normalize()

                // Current forward direction (camera -> target) derived from the
                // controller's yaw/pitch (target/radius don't affect direction).
                const cosPitch = Math.cos(controller.pitch)
                const currentOffsetDir = new THREE.Vector3(
                  cosPitch * Math.cos(controller.yaw),
                  cosPitch * Math.sin(controller.yaw),
                  Math.sin(controller.pitch),
                )
                const currentForwardDir = currentOffsetDir.multiplyScalar(-1).normalize()

                // Use the same angular margin for both frustum checks and for
                // ensuring the Sun isn't hidden behind the focused body.
                const marginRad = sunOcclusionMarginRad

                // If the Sun is too close to the view center, it can be
                // completely occluded by the focused body (which is centered
                // at the camera target). So we require the Sun to be separated
                // from center by more than the body's angular radius.
                const bodyAngRad = Math.asin(THREE.MathUtils.clamp(radiusWorld / nextRadius, 0, 1))
                const minSeparationRad = bodyAngRad + marginRad

                const sunAngle = currentForwardDir.angleTo(sunDir)
                const sunInFov = isDirectionWithinFov({
                  cameraForwardDir: currentForwardDir,
                  dirToPoint: sunDir,
                  cameraFovDeg: next.cameraFovDeg,
                  cameraAspect: camera.aspect,
                  marginRad,
                })
                const sunNotOccluded = sunAngle >= minSeparationRad

                if (!sunInFov || !sunNotOccluded) {
                  const angles = computeOrbitAnglesToKeepPointInView({
                    pointWorld: sunPosOrbit,
                    cameraFovDeg: next.cameraFovDeg,
                    cameraAspect: camera.aspect,
                    desiredOffAxisRad: minSeparationRad,
                    marginRad,
                  })

                  if (angles) {
                    controller.yaw = angles.yaw
                    controller.pitch = angles.pitch
                  }
                }
              }
            }

            // For focus-body selection (dropdown), force the camera to look at
            // the rebased origin and update radius immediately.
            focusOn?.(new THREE.Vector3(0, 0, 0), {
              radius: nextRadius,
              immediate: true,
            })
          }

          lastAutoZoomFocusBody = next.focusBody
        }
      }

      centerPositions.clear()
      centerPositions.set(observerKey, [0, 0, 0])
      if (next.orbitPathsEnabled && hiddenCenterKeys.length) {
        if (hiddenCenterSample?.etSec !== next.etSec) {
          const positions = Promise.all(
            hiddenCenterKeys.map(async (center) => {
              try {
                const state = await cachedSpice.kit.getState({
                  target: center,
                  observer: observerKey,
                  at: next.etSec,
                  frame,
                })
                return [center, state.position] as const
              } catch (error) {
                if (!isDisposed()) console.warn('Orbit guide center unavailable', center, error)
                return null
              }
            }),
          )
          hiddenCenterSample = { etSec: next.etSec, positions }
        }
        const positions = await hiddenCenterSample.positions
        if (isDisposed() || token !== sceneUpdateToken) return
        for (const entry of positions) {
          if (entry) centerPositions.set(...entry)
        }
      }
      bodyVisibility.clear()

      for (const b of bodies) {
        const state = b.lastState
        if (!state) continue

        centerPositions.set(String(b.body), state.position)
        bodyVisibility.set(b.bodyId, b.mesh.visible)

        const rebasedKm = rebasePositionKm(state.position, focusPosKm)
        b.mesh.position.set(rebasedKm[0] * kmToWorld, rebasedKm[1] * kmToWorld, rebasedKm[2] * kmToWorld)

        // Update mesh scale (true scaling)
        let radiusWorld = computeBodyRadiusWorld({
          radiusKm: b.radiusKm,
          kmToWorld,
          mode: 'true',
        })

        radiusWorld *= b.kind === 'star' ? next.sunScaleMultiplier : next.planetScaleMultiplier

        b.mesh.scale.setScalar(radiusWorld)

        const bodyFixedRotation = b.bodyFixedFrame ? b.lastBodyFixedRotation : undefined

        // Apply the body-fixed frame orientation to the mesh so textures
        // rotate with the body.
        if (bodyFixedRotation) {
          b.mesh.setRotationFromMatrix(mat3ToMatrix4(bodyFixedRotation))
        }

        // Until now the unit sphere and its rings would sit at the origin.
        if (!b.mesh.parent) {
          scene.add(b.mesh)
          pickables.push(b.mesh)
        }

        if (b.axes) {
          const visible = next.showBodyFixedAxes && Boolean(b.bodyFixedFrame)
          b.axes.object.visible = visible

          if (visible && b.bodyFixedFrame) {
            b.axes.setPose({ position: b.mesh.position, rotationJ2000: bodyFixedRotation })
          }
        }
      }

      // Update orbit paths after primary/body positions are known.
      if (orbitPaths) {
        orbitPaths.object.visible = next.orbitPathsEnabled
        if (next.orbitPathsEnabled) {
          orbitPaths.update({
            etSec: next.etSec,
            focusPosKm,
            centerPositions,
            bodyVisibility,
            settings: {
              lineWidthPx: next.orbitLineWidthPx,
              samplesPerOrbit: next.orbitSamplesPerOrbit,
              maxTotalPoints: next.orbitMaxTotalPoints,
              minPointsPerOrbit: ORBIT_MIN_POINTS_PER_ORBIT,
              antialias: true,
            },
          })
        }
      }

      if (j2000Axes) {
        j2000Axes.object.visible = next.showJ2000Axes
        if (next.showJ2000Axes) {
          j2000Axes.setPose({ position: new THREE.Vector3(0, 0, 0) })
        }
      }

      light.position.set(...sunDirKm).multiplyScalar(kmToWorld)
      const direction = new THREE.Vector3()
      for (const body of bodies) {
        if (!body.update || !body.lastState) continue
        direction.set(...rebasePositionKm(starPosKm, body.lastState.position))
        const sunDistanceKm = direction.length()
        body.update({
          sunDirWorld: direction.normalize(),
          sunDistanceKm,
          etSec: next.etSec,
          sunLightIntensity: next.sunLightIntensity,
        })
      }

      // Record label overlay inputs so we can update it on camera movement.
      latestLabelOverlayOptions = {
        bodies: labelBodies,
        focusBodyId: next.focusBody,
        selectedBodyId: selectedBodyIdRef.current,
        labelsEnabled: next.labelsEnabled,
        occlusionEnabled: next.labelOcclusionEnabled,
        pickables,
        sunScaleMultiplier: next.sunScaleMultiplier,
        planetScaleMultiplier: next.planetScaleMultiplier,
      }

      invalidate()
    } catch (err) {
      if (isDisposed()) return
      if (required) throw err
      console.warn('Scene update failed', err)
    }
  }

  const onDrawingBufferResize = ({ width, height }: { width: number; height: number }) => {
    drawingHeight = height
    orbitPaths?.setResolution(width, height)
    resizeComposition?.()
  }

  resources.add(() => {
    latestLabelOverlayOptions = null
  })

  return {
    spice: cachedSpice,
    pickables,
    updateScene,
    startBackgroundLoads,
    afterRender,
    onDrawingBufferResize,
    dispose: resources.dispose,
  }
}
