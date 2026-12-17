import { lazy, Suspense, useCallback, useEffect, useId, useMemo, useRef, useState, type ChangeEvent } from 'react'
import * as THREE from 'three'
import type { SpiceAsync } from '@rybosome/tspice'
import type { CameraController, CameraControllerState } from './controls/CameraController.js'
import { normalizeColorHex } from './normalizeColorHex.js'
import { HexColorInput } from './ui/HexColorInput.js'
import { useKeyboardControls } from './controls/useKeyboardControls.js'
import { computeBodyRadiusWorld } from './scene/bodyScaling.js'
import { createTimeStore, useTimeStoreSelector } from './time/timeStore.js'
import { computeDefaultResumeRateSecPerSecForZoomSlider } from './time/defaultPlaybackRate.js'
import { usePlaybackTicker } from './time/usePlaybackTicker.js'
import { PlaybackControls } from './ui/PlaybackControls.js'
import { computeOrbitAnglesToKeepPointInView, isDirectionWithinFov } from './controls/sunFocus.js'

import { HelpOverlay } from './ui/HelpOverlay.js'
import { InfoOverlay } from './ui/InfoOverlay.js'
import { SelectionInspector } from './ui/SelectionInspector.js'
import { sampleBodyLighting } from './e2eHooks/bodyLightingProbe.js'
import { markTspiceViewerRenderedScene } from './e2eHooks/index.js'
import { installSceneInteractions, type SceneInteractions } from './interaction/installSceneInteractions.js'
import { RenderHud, type RenderHudStats } from './renderer/RenderHud.js'
import { createThreeRuntime, type ThreeRuntime } from './renderer/createThreeRuntime.js'
import { parseSceneCanvasRuntimeConfigFromLocationSearch } from './runtimeConfig/sceneCanvasRuntimeConfig.js'
import { initSpiceSceneRuntime, type SpiceSceneRuntime } from './scene/runtime/initSpiceSceneRuntime.js'
import type { SceneDefinition } from './scenes/sceneDefinition.js'
import { applySnapshotView, captureSnapshotView } from './snapshot/sceneSnapshotAdapter.js'
import {
  buildSceneSnapshotShareUrl,
  INITIAL_SNAPSHOT_SHARE_STATE,
  reduceSnapshotShareState,
} from './snapshot/sceneSnapshotShare.js'
import { snapshotCameraToControllerState, type SceneSnapshotRestore } from './snapshot/sceneSnapshot.js'
import type { SceneSnapshotV2 } from './snapshot/sceneSnapshotV2.js'

import { SkyDestination, type SkyHandle } from './atlas/SkyDestination'
import type { Guide } from './atlas/draw'
import { systems } from './atlas/systems'

const StarAtlas = lazy(() => import('./atlas/StarAtlas'))

const PLANET_SCALE_MAX = 800
const PLANET_SCALE_SLIDER_MAX = Math.round(20 * Math.log10(PLANET_SCALE_MAX))

function planetScaleSliderForMultiplier(multiplier: number): number {
  if (!Number.isFinite(multiplier) || multiplier <= 1) return 0
  return THREE.MathUtils.clamp(Math.round(20 * Math.log10(multiplier)), 0, PLANET_SCALE_SLIDER_MAX)
}

type AdvancedPaneId = 'atlas' | 'time' | 'scale' | 'guides' | 'orbits' | 'system' | 'rendering'

type AdvancedHelpTopicId =
  | 'zoom'
  | 'cameraFov'
  | 'scalePresets'
  | 'planetScale'
  | 'sunScale'
  | 'orbitLineWidth'
  | 'orbitSamples'
  | 'orbitMaxPoints'
  | 'quantum'
  | 'animatedSky'
  | 'skyTwinkle'
  | 'labelOcclusion'
  | 'bodyFixedAxes'
  | 'renderHud'
  | 'j2000Axes'

const ADVANCED_PANES: Array<{ id: AdvancedPaneId; tabLabel: string; title: string; summary: string }> = [
  { id: 'atlas', tabLabel: 'ATLAS', title: 'Star atlas', summary: '' },
  {
    id: 'time',
    tabLabel: 'TIME',
    title: 'TIME',
    summary: 'UTC/ET display, scrubber, and playback controls.',
  },
  {
    id: 'scale',
    tabLabel: 'SCALE',
    title: 'SCALE',
    summary: 'Scale presets, body scaling, zoom, and camera FOV.',
  },
  {
    id: 'guides',
    tabLabel: 'GUIDES',
    title: 'GUIDES',
    summary: 'Focus target, labels, axes, and visual overlays.',
  },
  {
    id: 'orbits',
    tabLabel: 'ORBITS',
    title: 'ORBITS',
    summary: 'Orbit line fidelity vs speed. These settings can strongly affect CPU/GPU and memory.',
  },
  {
    id: 'system',
    tabLabel: 'SYSTEM',
    title: 'SYSTEM',
    summary: 'Performance toggles and snapshot state sharing.',
  },
  {
    id: 'rendering',
    tabLabel: 'RENDERING',
    title: 'RENDERING',
    summary: 'Stellar emission, lighting, and bloom.',
  },
]

const ADVANCED_HELP: Record<AdvancedHelpTopicId, { title: string; short: string; body: string[] }> = {
  zoom: {
    title: 'Zoom',
    short: 'Adjust camera distance (same as wheel/pinch zoom).',
    body: [
      "Zoom controls the camera's distance from the current target.",
      'It is equivalent to using the scroll wheel (desktop) or pinch gesture (touch).',
      'Zoom limits are set by the current scene.',
    ],
  },
  cameraFov: {
    title: 'Camera FOV',
    short: 'Wider = more scene, narrower = more zoom.',
    body: [
      'Field-of-view controls how wide the camera sees (like a lens).',
      'Lower values feel more zoomed-in; higher values feel wider/"fisheye".',
      'This does not change body positions—only how the camera projects the scene.',
    ],
  },
  scalePresets: {
    title: 'Scale presets',
    short: 'Switch between close-up planetary views and a system-wide view.',
    body: [
      'Planetary: true-to-scale body sizes and a close-up camera view on a planet.',
      'Solar: enlarged body sizes and a wide system overview centered on the star.',
      'Presets only affect rendered sizes and camera framing; SPICE positions are unchanged.',
    ],
  },
  planetScale: {
    title: 'Planet scale',
    short: 'Makes planets easier to see/click.',
    body: [
      'Boosts the rendered size of planets and moons.',
      'Useful when zoomed far out or when focusing the star (so nearby planets are still clickable).',
      'This is a visual exaggeration only; orbits/positions remain physically accurate.',
    ],
  },
  sunScale: {
    title: 'Star scale',
    short: 'Helps keep the star visible at long distances.',
    body: [
      'Boosts the rendered radius of the star.',
      'Useful when focusing outer planets so the star stays visible and easier to locate.',
      'Visual-only; SPICE positions are unchanged.',
    ],
  },
  orbitLineWidth: {
    title: 'Orbit line width',
    short: 'Thicker lines are easier to see (slightly heavier to draw).',
    body: [
      'Controls the on-screen thickness of orbit paths.',
      'Higher values are more visible but can look busy and may cost a bit of GPU time.',
    ],
  },
  orbitSamples: {
    title: 'Samples per orbit',
    short: 'More samples = smoother orbits, slower updates.',
    body: [
      'Number of points used to approximate each orbit path.',
      'Higher values produce smoother curves but increase CPU work and memory.',
      'If performance drops, lower this first.',
    ],
  },
  orbitMaxPoints: {
    title: 'Max orbit points',
    short: 'Hard cap to keep orbit rendering bounded.',
    body: [
      'Caps the total number of orbit points kept across all bodies.',
      'If you enable many orbits or use high samples-per-orbit, this prevents runaway memory use.',
      'Lower values can improve performance but may reduce orbit detail.',
    ],
  },
  quantum: {
    title: 'Quantum (s)',
    short: 'Minimum time step used by stepping/playback.',
    body: [
      'Sets the smallest time increment used when stepping simulation time.',
      'Smaller values make stepping finer-grained but can increase work per second of playback.',
    ],
  },
  animatedSky: {
    title: 'Milky Way',
    short: 'Toggle the background Milky Way skydome (can cost GPU).',
    body: [
      'Enables the Milky Way skydome shader.',
      'Turn off for maximum performance, to reduce motion, or for deterministic screenshots.',
    ],
  },
  skyTwinkle: {
    title: 'Sky twinkle',
    short: 'Twinkling stars (adds a lightweight RAF loop).',
    body: ['Enables star twinkle in the background sky.', 'Turn off to reduce motion or slightly reduce GPU/CPU work.'],
  },
  labelOcclusion: {
    title: 'Label occlusion',
    short: 'Hide labels behind planets to reduce clutter.',
    body: [
      'When enabled, labels will hide when the body is behind something else in the scene.',
      'This can reduce clutter when many labels overlap, but may hide labels you expect to see.',
    ],
  },
  bodyFixedAxes: {
    title: 'Body-fixed axes',
    short: 'Axes that rotate with the focused body.',
    body: [
      'Shows a local coordinate frame that rotates with the focused body.',
      'Useful for understanding rotation/orientation compared to inertial axes.',
    ],
  },
  renderHud: {
    title: 'Render HUD',
    short: 'FPS + draw calls + camera stats overlay.',
    body: [
      'Shows a small on-screen heads-up display with render performance stats and camera values.',
      'Useful for debugging and performance tuning.',
    ],
  },
  j2000Axes: {
    title: 'Scene axes',
    short: 'Global inertial reference frame axes.',
    body: [
      'Shows the axes of the scene’s inertial frame.',
      'This is separate from body-fixed axes, which rotate with a body.',
    ],
  },
}

function AdvancedHelpButton({
  topic,
  onOpen,
}: {
  topic: AdvancedHelpTopicId
  onOpen: (topic: AdvancedHelpTopicId) => void
}) {
  const h = ADVANCED_HELP[topic]
  return (
    <button
      className="controlHelpButton"
      onClick={() => onOpen(topic)}
      type="button"
      aria-label={`Help: ${h.title}`}
      title={h.short}
    >
      ?
    </button>
  )
}

const INVALID_SNAPSHOT_NOTICE = 'Invalid shared snapshot URL. Loaded default scene state instead.'

/**
 * Main Three.js scene canvas + runtime initializer for the orrery app.
 */
export function SceneCanvas({
  definition,
  snapshot,
  invalidSnapshot,
}: {
  definition: SceneDefinition
  snapshot?: SceneSnapshotRestore
  invalidSnapshot?: boolean
}) {
  const bodiesById = useMemo(() => new Map(definition.bodies.map((body) => [body.id, body])), [definition])
  const starId = definition.primaryLight.bodyId
  const starLabel = bodiesById.get(starId)?.style.label ?? starId
  const surfaceHome = bodiesById.get(definition.viewer.initialFocusId)?.focusLongitudeRad != null
  const initialScalePreset = definition.viewer.initialScalePreset ?? 'planetary'
  const initialScale = definition.viewer.scalePresets[initialScalePreset]
  const [timeStore] = useState(() => createTimeStore(definition.time))
  const sceneReadyRef = useRef(false)
  const [sceneStartupError, setSceneStartupError] = useState<string | null>(null)
  const containerRef = useRef<HTMLDivElement | null>(null)
  const canvasRef = useRef<HTMLCanvasElement | null>(null)

  const controllerRef = useRef<CameraController | null>(null)
  const cameraRef = useRef<THREE.PerspectiveCamera | null>(null)
  const rendererRef = useRef<THREE.WebGLRenderer | null>(null)
  const sceneRef = useRef<THREE.Scene | null>(null)
  const invalidateRef = useRef<(() => void) | null>(null)
  const renderOnceRef = useRef<((timeMs?: number) => void) | null>(null)
  const skyAnimationActiveRef = useRef(false)
  const cancelFocusTweenRef = useRef<(() => void) | null>(null)

  const rendererRuntimeRef = useRef<ThreeRuntime | null>(null)

  const runtimeConfig = useMemo(() => parseSceneCanvasRuntimeConfigFromLocationSearch(window.location.search), [])

  const {
    isE2e,
    enableLogDepth,
    starSeed,
    animatedSky: animatedSkyDefault,
    skyTwinkle: skyTwinkleDefault,
    initialEt,
    sunPostprocessMode,
    sunExposure,
    sunToneMap,
    sunBloomThreshold,
    sunBloomStrength,
    sunBloomRadius,
    sunBloomResolutionScale,
  } = runtimeConfig

  const [focusBody, setFocusBody] = useState<string>(definition.viewer.initialFocusId)
  const [showJ2000Axes, setShowJ2000Axes] = useState(false)
  const [showBodyFixedAxes, setShowBodyFixedAxes] = useState(false)
  // Selected body (promoted from local closure variable for inspector panel)
  const [selectedBody, setSelectedBody] = useState<string | null>(null)
  const [spiceClient, setSpiceClient] = useState<SpiceAsync | null>(null)
  const [bootSnapshotNotice, setBootSnapshotNotice] = useState<string | null>(
    invalidSnapshot ? INVALID_SNAPSHOT_NOTICE : null,
  )

  // Sun postprocess tuning (ephemeral; adjustable live via the RENDERING pane).
  const [sunPostprocessExposure, setSunPostprocessExposure] = useState(sunExposure)
  const [sunPostprocessToneMap, setSunPostprocessToneMap] = useState(sunToneMap)
  const [sunPostprocessBloomThreshold, setSunPostprocessBloomThreshold] = useState(sunBloomThreshold)
  const [sunPostprocessBloomStrength, setSunPostprocessBloomStrength] = useState(sunBloomStrength)
  const [sunPostprocessBloomRadius, setSunPostprocessBloomRadius] = useState(sunBloomRadius)
  const [sunPostprocessBloomResolutionScale, setSunPostprocessBloomResolutionScale] = useState(sunBloomResolutionScale)

  // Advanced tuning sliders (ephemeral, local state only)
  const homeSystem = systems.find((s) => s.scene === definition.id)
  const destination = systems.find((s) => s !== homeSystem)
  const panes = homeSystem ? ADVANCED_PANES : ADVANCED_PANES.filter((p) => p.id !== 'atlas')
  const [atlasGuide, setAtlasGuide] = useState<Guide>('rings')
  const [advancedPane, setAdvancedPane] = useState<AdvancedPaneId>(panes[0].id)
  const [advancedHelpTopic, setAdvancedHelpTopic] = useState<AdvancedHelpTopicId | null>(null)
  const [snapshotShareState, setSnapshotShareState] = useState(() => ({ ...INITIAL_SNAPSHOT_SHARE_STATE }))

  const controlsTabsId = useId()

  const activeAdvancedPane = panes.find((p) => p.id === advancedPane) ?? panes[0]

  const [cameraFovDeg, setCameraFovDeg] = useState(definition.viewer.cameraFovDeg)

  // Lighting + star appearance defaults.
  const AMBIENT_LIGHT_INTENSITY_DEFAULT = definition.viewer.ambientLightIntensity
  const SUN_LIGHT_INTENSITY_DEFAULT = definition.primaryLight.intensity
  const SUN_EMISSIVE_INTENSITY_DEFAULT = bodiesById.get(starId)?.style.appearance.emission?.intensity ?? 0
  const SUN_EMISSIVE_COLOR_DEFAULT = bodiesById.get(starId)?.style.appearance.emission?.color ?? '#000000'

  const [ambientLightIntensity, setAmbientLightIntensity] = useState(AMBIENT_LIGHT_INTENSITY_DEFAULT)
  const [sunLightIntensity, setSunLightIntensity] = useState(SUN_LIGHT_INTENSITY_DEFAULT)
  const [sunEmissiveIntensity, setSunEmissiveIntensity] = useState(SUN_EMISSIVE_INTENSITY_DEFAULT)
  const [sunEmissiveColor, setSunEmissiveColor] = useState(SUN_EMISSIVE_COLOR_DEFAULT)

  // Render HUD toggle (ephemeral, not persisted)
  const [showRenderHud, setShowRenderHud] = useState(false)

  // Orbit path tuning (ephemeral)
  const [orbitLineWidthPx, setOrbitLineWidthPx] = useState(1.5)
  const [orbitSamplesPerOrbit, setOrbitSamplesPerOrbit] = useState(512)
  const [orbitMaxTotalPoints, setOrbitMaxTotalPoints] = useState(10_000)
  // The scene chooses whether its orbit guides are visible on arrival.
  const [orbitPathsEnabled, setOrbitPathsEnabled] = useState(definition.viewer.initialOrbitPaths ?? false)
  // Sun visual scale multiplier: 1 = true size, >1 = enlarged for visibility.
  // This is ephemeral (not persisted) and only affects the Sun's rendered radius.
  const [sunScaleMultiplier, setSunScaleMultiplier] = useState(initialScale.starMultiplier)
  // Labels toggle (non-advanced, default off)
  const [labelsEnabled, setLabelsEnabled] = useState(false)
  // Occlusion toggle for labels (advanced, default off)
  const [labelOcclusionEnabled, setLabelOcclusionEnabled] = useState(false)

  // Sky effects.
  const [animatedSky, setAnimatedSky] = useState(animatedSkyDefault)

  // Star twinkle is separate from the Milky Way toggle.
  const [skyTwinkle, setSkyTwinkle] = useState(skyTwinkleDefault)

  const twinkleEnabled = skyTwinkle && !isE2e
  const skyAnimationActive = spiceClient != null && (animatedSky || twinkleEnabled) && !isE2e

  // Planet visual scale multiplier (applies to all non-Sun bodies, including the Moon).
  // Uses a log-scale slider so the range can go "absurdly" large without being fiddly.
  // This is ephemeral (not persisted) and only affects rendered radii.
  const [planetScaleSlider, setPlanetScaleSlider] = useState(() =>
    planetScaleSliderForMultiplier(initialScale.planetMultiplier),
  )
  const [scalePreset, setScalePreset] = useState(() => {
    if (!surfaceHome) return initialScalePreset
    const overview = definition.viewer.scalePresets.solar
    if (
      snapshot?.scale.sunScaleMultiplier === overview.starMultiplier &&
      snapshot.scale.planetScaleMultiplier === overview.planetMultiplier
    )
      return 'solar'
    return initialScalePreset
  })

  const planetScaleMultiplier = useMemo(
    () => Math.min(PLANET_SCALE_MAX, Math.pow(10, planetScaleSlider / 20)),
    [planetScaleSlider],
  )

  // HUD stats state - updated on render frames when HUD is enabled
  const [hudStats, setHudStats] = useState<RenderHudStats | null>(null)

  const formatScaleMultiplier = (m: number) => {
    if (!Number.isFinite(m)) return String(m)
    if (m < 10) return m.toFixed(2).replace(/\.00$/, '')
    if (m < 1000) return String(Math.round(m))
    return m.toExponential(1)
  }

  const quantumSec = useTimeStoreSelector(timeStore, (s) => s.quantumSec)

  // Keep these baked-in for now (no user-facing tuning).
  const focusDistanceMultiplier = 4
  const sunOcclusionMarginRad = 0

  const focusOptions = definition.bodies

  // Keep renderer units consistent across the app. This matches the value used
  // inside the renderer effect.
  const kmToWorld = 1 / 1_000_000

  // The renderer/bootstrap `useEffect` is mounted once, so capture the initial
  // runtime config it needs without having to re-run on UI toggles.
  const initRuntimeConfigRef = useRef({
    definition,
    snapshot,
    isE2e,
    enableLogDepth,
    starSeed,
    initialEt,
    sunPostprocessMode,
    sunExposure,
    sunToneMap,
    sunBloomThreshold,
    sunBloomStrength,
    sunBloomRadius,
    sunBloomResolutionScale,
    kmToWorld,
    animatedSky,
    twinkleEnabled,
  })

  const controlsButton = useRef<HTMLButtonElement>(null)
  const skyDestination = useRef<SkyHandle>(null)
  // Control pane starts collapsed on all screen sizes.
  const [overlayOpen, setOverlayOpen] = useState(false)
  const atlasOpen = overlayOpen && advancedPane === 'atlas'
  const [panModeEnabled, setPanModeEnabled] = useState(false)
  // New: Look mode toggle for touch - when enabled, 1-finger drag does free-look instead of orbit
  const [lookModeEnabled, setLookModeEnabled] = useState(false)

  const [helpOpen, setHelpOpen] = useState(false)
  const panModeEnabledRef = useRef(panModeEnabled)
  const lookModeEnabledRef = useRef(lookModeEnabled)
  const focusOnOriginRef = useRef<(() => void) | null>(null)
  const selectedBodyIdRef = useRef<string | undefined>(undefined)
  const selectBodyRef = useRef<SceneInteractions['selectBody'] | null>(null)
  const initialControllerStateRef = useRef<CameraControllerState | null>(null)
  const skipAutoZoomForNextFocusBodyRef = useRef<string | null>(null)
  const initialPlanetaryRadiusRef = useRef<number | null>(null)

  // Track current focus body for keyboard reset logic.
  const focusBodyRef = useRef<string | null>(focusBody)
  focusBodyRef.current = focusBody

  // Per-body reset presets (used by keyboard Reset / R).
  const resetControllerStateByBodyRef = useRef(new Map(definition.viewer.homePoses))
  // Ref for resetting look offset (used by keyboard Escape and focus changes)
  const resetLookOffsetRef = useRef<(() => void) | null>(null)
  panModeEnabledRef.current = panModeEnabled
  lookModeEnabledRef.current = lookModeEnabled

  const handleQuantumChange = useCallback(
    (e: ChangeEvent<HTMLInputElement>) => {
      const value = Number(e.target.value)
      if (value > 0) {
        timeStore.setQuantumSec(value)
      }
    },
    [timeStore],
  )

  // Camera zoom (controller.radius) exposed as a log-scale slider.
  // 0 = closest (zoom in), 100 = farthest (zoom out).
  const [zoomSlider, setZoomSlider] = useState(50)
  const zoomSliderDraggingRef = useRef(false)
  const zoomSliderPendingValueRef = useRef<number | null>(null)
  const zoomSliderRafRef = useRef<number | null>(null)

  const formatZoomSliderPercent = (v: number) => {
    const s = v.toFixed(1).replace(/\.0$/, '')
    return `${s}%`
  }

  const zoomSliderForRadius = useCallback((radius: number, minRadius: number, maxRadius: number) => {
    const r = THREE.MathUtils.clamp(radius, minRadius, maxRadius)
    const minL = Math.log(minRadius)
    const maxL = Math.log(maxRadius)
    const t = (Math.log(r) - minL) / (maxL - minL)
    // Use half-steps for smoother dragging without overloading the controller.
    return THREE.MathUtils.clamp(Math.round(t * 200) / 2, 0, 100)
  }, [])

  const radiusForZoomSlider = useCallback((slider: number, minRadius: number, maxRadius: number) => {
    const minL = Math.log(minRadius)
    const maxL = Math.log(maxRadius)
    const t = THREE.MathUtils.clamp(slider, 0, 100) / 100
    return Math.exp(minL + t * (maxL - minL))
  }, [])

  const getDefaultResumeRateSecPerSec = useCallback(() => {
    const controller = controllerRef.current
    if (controller) {
      const slider = zoomSliderForRadius(controller.radius, controller.minRadius, controller.maxRadius)
      return computeDefaultResumeRateSecPerSecForZoomSlider(slider, definition.time.resumeRates)
    }

    // Fallback: use the last-known slider UI state if the controller is not ready.
    return computeDefaultResumeRateSecPerSecForZoomSlider(zoomSlider, definition.time.resumeRates)
  }, [definition.time.resumeRates, zoomSlider, zoomSliderForRadius])

  useEffect(() => {
    if (!overlayOpen) return

    // Poll occasionally so the slider stays in sync with wheel/pinch/keyboard zoom
    // without re-rendering every animation frame.
    const interval = window.setInterval(() => {
      const controller = controllerRef.current
      if (!controller) return

      if (zoomSliderDraggingRef.current) return

      const next = zoomSliderForRadius(controller.radius, controller.minRadius, controller.maxRadius)
      setZoomSlider((prev) => (Math.abs(prev - next) >= 0.5 ? next : prev))
    }, 200)

    return () => {
      window.clearInterval(interval)

      // Ensure we don't apply stale zoom work after close/unmount.
      if (zoomSliderRafRef.current != null) {
        window.cancelAnimationFrame(zoomSliderRafRef.current)
        zoomSliderRafRef.current = null
      }
      zoomSliderPendingValueRef.current = null
      zoomSliderDraggingRef.current = false
    }
  }, [overlayOpen, zoomSliderForRadius])

  const applyZoomSliderValue = useCallback(
    (value: number) => {
      const controller = controllerRef.current
      const camera = cameraRef.current
      if (!controller || !camera) return

      cancelFocusTweenRef.current?.()

      controller.radius = radiusForZoomSlider(value, controller.minRadius, controller.maxRadius)
      controller.applyToCamera(camera)
      invalidateRef.current?.()
    },
    [radiusForZoomSlider],
  )

  const scheduleApplyZoomSliderValue = useCallback(
    (value: number) => {
      zoomSliderPendingValueRef.current = value
      if (zoomSliderRafRef.current != null) return

      zoomSliderRafRef.current = window.requestAnimationFrame(() => {
        zoomSliderRafRef.current = null
        const pending = zoomSliderPendingValueRef.current
        if (pending == null) return
        zoomSliderPendingValueRef.current = null
        applyZoomSliderValue(pending)
      })
    },
    [applyZoomSliderValue],
  )

  const flushZoomSlider = useCallback(() => {
    const pending = zoomSliderPendingValueRef.current
    if (pending == null) return

    zoomSliderPendingValueRef.current = null

    if (zoomSliderRafRef.current != null) {
      window.cancelAnimationFrame(zoomSliderRafRef.current)
      zoomSliderRafRef.current = null
    }
    applyZoomSliderValue(pending)
  }, [applyZoomSliderValue])

  const handleZoomSliderInput = useCallback(
    (e: ChangeEvent<HTMLInputElement>) => {
      const value = Number(e.target.value)
      setZoomSlider(value)
      scheduleApplyZoomSliderValue(value)
    },
    [scheduleApplyZoomSliderValue],
  )

  const refocusBody = useCallback(
    (scale?: { planetMultiplier: number; starMultiplier: number }) => {
      const ui = latestUiRef.current
      void updateSceneRef.current?.(
        {
          ...ui,
          etSec: timeStore.getState().etSec,
          planetScaleMultiplier: scale?.planetMultiplier ?? ui.planetScaleMultiplier,
          sunScaleMultiplier: scale?.starMultiplier ?? ui.sunScaleMultiplier,
        },
        { refocus: true },
      )
    },
    [timeStore],
  )

  const applyScalePreset = useCallback(
    (preset: 'planetary' | 'solar') => {
      setScalePreset(preset)
      cancelFocusTweenRef.current?.()

      const controller = controllerRef.current
      const camera = cameraRef.current
      if (!controller || !camera) return

      // Cancel any in-flight slider drag/apply so preset changes are immediate.
      zoomSliderDraggingRef.current = false
      zoomSliderPendingValueRef.current = null
      if (zoomSliderRafRef.current != null) {
        window.cancelAnimationFrame(zoomSliderRafRef.current)
        zoomSliderRafRef.current = null
      }

      const settings = definition.viewer.scalePresets[preset]
      setPlanetScaleSlider(planetScaleSliderForMultiplier(settings.planetMultiplier))
      setSunScaleMultiplier(settings.starMultiplier)
      controller.setRadiusLimits(definition.viewer.radiusLimits)
      setFocusBody(settings.focusId)

      if (settings.cameraPose) {
        if (focusBodyRef.current !== settings.focusId) {
          skipAutoZoomForNextFocusBodyRef.current = settings.focusId
        }
        controller.restore(settings.cameraPose)
      } else if (bodiesById.get(settings.focusId)?.focusLongitudeRad != null) {
        // A focus change samples the meridian automatically. Re-selecting the
        // preset on the same body needs a fresh sample at the requested scale.
        if (focusBodyRef.current === settings.focusId) refocusBody(settings)
      } else if (initialPlanetaryRadiusRef.current != null) {
        controller.radius = THREE.MathUtils.clamp(
          initialPlanetaryRadiusRef.current,
          controller.minRadius,
          controller.maxRadius,
        )
      }

      // Keep slider UI in-sync immediately (no need to wait for the overlay polling interval).
      setZoomSlider(zoomSliderForRadius(controller.radius, controller.minRadius, controller.maxRadius))

      controller.applyToCamera(camera)
      invalidateRef.current?.()
    },
    [bodiesById, definition.viewer, refocusBody, zoomSliderForRadius],
  )

  // Enable keyboard controls (disabled in e2e mode)
  useKeyboardControls({
    timeStore,
    controllerRef,
    cameraRef,
    canvasRef,
    invalidate: () => invalidateRef.current?.(),
    cancelFocusTween: () => cancelFocusTweenRef.current?.(),
    focusOnOrigin: () => focusOnOriginRef.current?.(),
    toggleHelp: () => setHelpOpen((open) => !open),
    resetLookOffset: () => resetLookOffsetRef.current?.(),
    refocusBody: surfaceHome ? refocusBody : undefined,
    initialControllerStateRef,
    resetControllerStateByBodyRef,
    focusBodyRef,
    toggleLabels: () => setLabelsEnabled((v) => !v),
    getDefaultResumeRateSecPerSec,
    enabled: !isE2e && spiceClient != null && !atlasOpen,
  })
  const refocusSun = async () => {
    const controller = controllerRef.current
    const camera = cameraRef.current
    if (!controller || !camera || !spiceClient) return

    // If a focus animation is in-flight, stop it so our manual camera move
    // isn't immediately overwritten.
    cancelFocusTweenRef.current?.()

    // If the current focus IS the sun, this button shouldn't do anything.
    if (focusBody === starId) return

    try {
      const etSec = timeStore.getState().etSec
      const focusMeta = bodiesById.get(focusBody)
      const star = bodiesById.get(starId)
      if (!focusMeta || !star) return
      const relativeStar = await spiceClient.kit.getState({
        target: String(star.body),
        observer: String(focusMeta.body),
        at: etSec,
        frame: definition.coordinates.frame,
      })
      if (controllerRef.current !== controller || focusBodyRef.current !== focusBody) return

      const sunPosOrbit = controller.toOrbitFrame(new THREE.Vector3(...relativeStar.position).multiplyScalar(kmToWorld))

      if (sunPosOrbit.lengthSq() < 1e-12) return

      const sunDir = sunPosOrbit.clone().normalize()

      // Compute current forward direction (camera -> target) derived from yaw/pitch.
      const cosPitch = Math.cos(controller.pitch)
      const currentOffsetDir = new THREE.Vector3(
        cosPitch * Math.cos(controller.yaw),
        cosPitch * Math.sin(controller.yaw),
        Math.sin(controller.pitch),
      )
      const currentForwardDir = currentOffsetDir.multiplyScalar(-1).normalize()

      // No additional Sun margin: just ensure the Sun isn't hidden directly
      // behind the focused body.
      const marginRad = sunOcclusionMarginRad

      // Ensure the Sun's center is offset from screen center by more than the
      // focused body's angular radius, so it can't be fully occluded.
      const radiusWorld = (() => {
        if (!focusMeta) return undefined

        const base = computeBodyRadiusWorld({
          radiusKm: focusMeta.style.radiusKm,
          kmToWorld,
          mode: 'true',
        })

        // Keep occlusion math consistent with the rendered body size.
        return focusBody === starId ? base * sunScaleMultiplier : base * planetScaleMultiplier
      })()

      const bodyAngRad =
        radiusWorld && controller.radius > 1e-12
          ? Math.asin(THREE.MathUtils.clamp(radiusWorld / controller.radius, 0, 1))
          : 0
      const minSeparationRad = bodyAngRad + marginRad

      // If we're zoomed in too far, it may be geometrically impossible to place
      // the Sun outside the body's projected disk while still staying in-frame.
      // In that case, zoom out just enough to make it possible.
      const halfV = THREE.MathUtils.degToRad(cameraFovDeg) / 2
      const halfH = Math.atan(Math.tan(halfV) * (camera.aspect || 1))
      const half = Math.min(halfV, halfH)
      const maxOffAxis = Math.max(0, half - marginRad)
      const maxDesiredOffAxis = maxOffAxis * 0.8

      if (radiusWorld != null && minSeparationRad > maxDesiredOffAxis && maxDesiredOffAxis > marginRad + 1e-6) {
        const maxBodyAng = maxDesiredOffAxis - marginRad
        const minRadiusForBodyAng = radiusWorld / Math.sin(maxBodyAng)
        controller.radius = Math.max(controller.radius, minRadiusForBodyAng)
      }

      const sunAngle = currentForwardDir.angleTo(sunDir)
      const sunInFov = isDirectionWithinFov({
        cameraForwardDir: currentForwardDir,
        dirToPoint: sunDir,
        cameraFovDeg,
        cameraAspect: camera.aspect,
        marginRad,
      })
      const sunNotOccluded = sunAngle >= minSeparationRad

      if (!sunInFov || !sunNotOccluded) {
        const angles = computeOrbitAnglesToKeepPointInView({
          pointWorld: sunPosOrbit,
          cameraFovDeg,
          cameraAspect: camera.aspect,
          desiredOffAxisRad: minSeparationRad,
          marginRad,
        })

        if (angles) {
          controller.yaw = angles.yaw
          controller.pitch = angles.pitch
        }
      }

      controller.applyToCamera(camera)
      invalidateRef.current?.()
    } catch (err) {
      console.warn('refocusSun failed', err)
    }
  }

  // Start the playback ticker (handles time advancement)
  usePlaybackTicker(timeStore, spiceClient != null)

  const updateSceneRef = useRef<SpiceSceneRuntime['updateScene'] | null>(null)

  // The renderer/bootstrap `useEffect` is mounted once, so it needs a ref to
  // read the latest UI state when async init completes.
  const latestUiRef = useRef({
    focusBody,
    showJ2000Axes,
    showBodyFixedAxes,
    cameraFovDeg,
    sunScaleMultiplier,
    planetScaleMultiplier,
    showRenderHud,

    orbitLineWidthPx,
    orbitSamplesPerOrbit,
    orbitMaxTotalPoints,
    orbitPathsEnabled,
    labelsEnabled,
    labelOcclusionEnabled,

    ambientLightIntensity,
    sunLightIntensity,
    sunEmissiveIntensity,
    sunEmissiveColor,
  })
  latestUiRef.current = {
    focusBody,
    showJ2000Axes,
    showBodyFixedAxes,
    cameraFovDeg,
    sunScaleMultiplier,
    planetScaleMultiplier,
    showRenderHud,

    orbitLineWidthPx,
    orbitSamplesPerOrbit,
    orbitMaxTotalPoints,
    orbitPathsEnabled,
    labelsEnabled,
    labelOcclusionEnabled,

    ambientLightIntensity,
    sunLightIntensity,
    sunEmissiveIntensity,
    sunEmissiveColor,
  }

  const captureSceneSnapshot = useCallback((): SceneSnapshotV2 | null => {
    const controller = controllerRef.current
    if (!controller) return null

    const time = timeStore.getState()
    const view = captureSnapshotView({
      controller,
      time: { ...time, quantumSec: THREE.MathUtils.clamp(time.quantumSec, 0.001, 86_400) },
      scale: {
        cameraFovDeg,
        sunScaleMultiplier,
        planetScaleMultiplier,
      },
      guides: {
        showJ2000Axes,
        showBodyFixedAxes,
        labelsEnabled,
        labelOcclusionEnabled,
      },
      orbitPaths: {
        enabled: orbitPathsEnabled,
        lineWidthPx: orbitLineWidthPx,
        samplesPerOrbit: orbitSamplesPerOrbit,
        maxTotalPoints: THREE.MathUtils.clamp(Math.round(orbitMaxTotalPoints), 256, 1_000_000),
      },
      system: {
        animatedSky,
        skyTwinkle,
        showRenderHud,
      },
      rendering: {
        ambientLightIntensity,
        sunLightIntensity,
        sunEmissiveIntensity,
        sunEmissiveColor,
        sunPostprocessExposure,
        sunPostprocessToneMap,
        sunPostprocessBloomThreshold,
        sunPostprocessBloomStrength,
        sunPostprocessBloomRadius,
        sunPostprocessBloomResolutionScale,
      },
    })
    return { ...view, v: 2, sceneId: definition.id, focusBodyId: focusBody }
  }, [
    timeStore,
    definition.id,
    focusBody,
    cameraFovDeg,
    sunScaleMultiplier,
    planetScaleMultiplier,
    showJ2000Axes,
    showBodyFixedAxes,
    labelsEnabled,
    labelOcclusionEnabled,
    orbitPathsEnabled,
    orbitLineWidthPx,
    orbitSamplesPerOrbit,
    orbitMaxTotalPoints,
    animatedSky,
    skyTwinkle,
    showRenderHud,
    ambientLightIntensity,
    sunLightIntensity,
    sunEmissiveIntensity,
    sunEmissiveColor,
    sunPostprocessExposure,
    sunPostprocessToneMap,
    sunPostprocessBloomThreshold,
    sunPostprocessBloomStrength,
    sunPostprocessBloomRadius,
    sunPostprocessBloomResolutionScale,
  ])

  const handleCreateSnapshotUrl = useCallback(() => {
    const snapshot = captureSceneSnapshot()
    if (!snapshot) return

    const shareUrl = buildSceneSnapshotShareUrl(snapshot, window.location.href, import.meta.env.BASE_URL)
    setSnapshotShareState((current) => reduceSnapshotShareState(current, { type: 'generated', url: shareUrl }))
  }, [captureSceneSnapshot])

  const handleCopySnapshotUrl = useCallback(async () => {
    const shareUrl = snapshotShareState.generatedUrl
    if (!shareUrl) return

    const applyCopyResult = (copied: boolean) => {
      setSnapshotShareState((current) =>
        reduceSnapshotShareState(current, { type: 'copy_result', copied, attemptedUrl: shareUrl }),
      )
    }

    if (!navigator.clipboard?.writeText) {
      applyCopyResult(false)
      return
    }

    try {
      await navigator.clipboard.writeText(shareUrl)
      applyCopyResult(true)
    } catch {
      applyCopyResult(false)
    }
  }, [snapshotShareState.generatedUrl])

  const applySceneSnapshot = useCallback(
    async (snapshot: SceneSnapshotRestore): Promise<void> => {
      const controller = controllerRef.current
      const camera = cameraRef.current
      if (!controller || !camera) return

      return applySnapshotView(snapshot, {
        cancelFocusTween: () => cancelFocusTweenRef.current?.(),
        setSkipAutoZoomForFocusBody: (nextFocusBody) => {
          // Keep this one-shot token tightly scoped to real focus changes.
          // If snapshot focus already matches current focus, don't arm a skip
          // token that may never be consumed by updateScene.
          skipAutoZoomForNextFocusBodyRef.current = nextFocusBody !== focusBodyRef.current ? nextFocusBody : null
        },

        applyScale: (next) => {
          setCameraFovDeg(next.cameraFovDeg)
          setSunScaleMultiplier(next.sunScaleMultiplier)
          setPlanetScaleSlider(planetScaleSliderForMultiplier(next.planetScaleMultiplier))
        },

        applyGuides: (next) => {
          setShowJ2000Axes(next.showJ2000Axes)
          setShowBodyFixedAxes(next.showBodyFixedAxes)
          setLabelsEnabled(next.labelsEnabled)
          setLabelOcclusionEnabled(next.labelOcclusionEnabled)
        },

        applyOrbitPaths: (next) => {
          setOrbitPathsEnabled(next.enabled)
          setOrbitLineWidthPx(next.lineWidthPx)
          setOrbitSamplesPerOrbit(next.samplesPerOrbit)
          setOrbitMaxTotalPoints(next.maxTotalPoints)
        },

        applySystem: (next) => {
          setAnimatedSky(next.animatedSky)
          setSkyTwinkle(next.skyTwinkle)
          setShowRenderHud(next.showRenderHud)
        },

        applyRendering: (next) => {
          setAmbientLightIntensity(next.ambientLightIntensity)
          setSunLightIntensity(next.sunLightIntensity)
          setSunEmissiveIntensity(next.sunEmissiveIntensity)
          const color = normalizeColorHex(next.sunEmissiveColor)
          if (color) setSunEmissiveColor(color)

          setSunPostprocessExposure(next.sunPostprocessExposure)
          setSunPostprocessToneMap(next.sunPostprocessToneMap)
          setSunPostprocessBloomThreshold(next.sunPostprocessBloomThreshold)
          setSunPostprocessBloomStrength(next.sunPostprocessBloomStrength)
          setSunPostprocessBloomRadius(next.sunPostprocessBloomRadius)
          setSunPostprocessBloomResolutionScale(next.sunPostprocessBloomResolutionScale)
        },

        applyFocusBody: (nextFocusBody) => {
          setFocusBody(nextFocusBody)
        },

        applyPlayer: (next) => {
          timeStore.restoreTime(next)
        },

        flushSceneUpdate: async (next) => {
          const update = updateSceneRef.current
          if (!update) return

          await update(
            {
              etSec: timeStore.getState().etSec,
              focusBody: next.focusBody,
              showJ2000Axes: next.guides.showJ2000Axes,
              showBodyFixedAxes: next.guides.showBodyFixedAxes,
              cameraFovDeg: next.scale.cameraFovDeg,
              sunScaleMultiplier: next.scale.sunScaleMultiplier,
              planetScaleMultiplier: next.scale.planetScaleMultiplier,

              orbitLineWidthPx: next.orbitPaths.lineWidthPx,
              orbitSamplesPerOrbit: next.orbitPaths.samplesPerOrbit,
              orbitMaxTotalPoints: next.orbitPaths.maxTotalPoints,
              orbitPathsEnabled: next.orbitPaths.enabled,
              labelsEnabled: next.guides.labelsEnabled,
              labelOcclusionEnabled: next.guides.labelOcclusionEnabled,

              ambientLightIntensity: next.rendering.ambientLightIntensity,
              sunLightIntensity: next.rendering.sunLightIntensity,
              sunEmissiveIntensity: next.rendering.sunEmissiveIntensity,
              sunEmissiveColor: next.rendering.sunEmissiveColor,
            },
            { required: !sceneReadyRef.current },
          )
        },

        applyCamera: (nextCamera) => {
          if (controllerRef.current !== controller) return
          controller.restoreSharedView(snapshotCameraToControllerState(nextCamera), nextCamera.orbitUp)
          controller.applyToCamera(camera)
          setZoomSlider(zoomSliderForRadius(controller.radius, controller.minRadius, controller.maxRadius))
          invalidateRef.current?.()
        },
      })
    },
    [timeStore, zoomSliderForRadius],
  )

  // Subscribe to time store changes and update the scene (without React rerenders)
  useEffect(() => {
    const unsubscribe = timeStore.subscribe(() => {
      if (!sceneReadyRef.current) return
      const etSec = timeStore.getState().etSec
      updateSceneRef.current?.({ etSec, ...latestUiRef.current })
    })
    return unsubscribe
  }, [timeStore])

  // Update scene when UI state changes (focus, axes toggles, camera options)
  useEffect(() => {
    if (!sceneReadyRef.current) return
    const etSec = timeStore.getState().etSec
    updateSceneRef.current?.({
      etSec,
      focusBody,
      showJ2000Axes,
      showBodyFixedAxes,
      cameraFovDeg,
      sunScaleMultiplier,
      planetScaleMultiplier,

      orbitLineWidthPx,
      orbitSamplesPerOrbit,
      orbitMaxTotalPoints,
      orbitPathsEnabled,
      labelsEnabled,
      labelOcclusionEnabled,

      ambientLightIntensity,
      sunLightIntensity,
      sunEmissiveIntensity,
      sunEmissiveColor,
    })
  }, [
    timeStore,
    focusBody,
    showJ2000Axes,
    showBodyFixedAxes,
    cameraFovDeg,
    sunScaleMultiplier,
    planetScaleMultiplier,
    orbitLineWidthPx,
    orbitSamplesPerOrbit,
    orbitMaxTotalPoints,
    orbitPathsEnabled,
    labelsEnabled,
    labelOcclusionEnabled,

    ambientLightIntensity,
    sunLightIntensity,
    sunEmissiveIntensity,
    sunEmissiveColor,
  ])

  // Imperatively update camera FOV when the slider changes
  useEffect(() => {
    const camera = cameraRef.current
    if (!camera) return
    camera.fov = cameraFovDeg
    camera.updateProjectionMatrix()
    invalidateRef.current?.()
  }, [cameraFovDeg])

  // Intentionally runs once (renderer/bootstrap):
  // - Uses refs / module singletons for anything that changes over time.
  // - Do not capture React state in this closure; plumb dynamic changes through
  //   `latestUiRef` + the dedicated update effects below.
  useEffect(() => {
    const canvas = canvasRef.current
    const container = containerRef.current
    if (!canvas || !container) return

    const { definition, isE2e, enableLogDepth, starSeed, animatedSky, twinkleEnabled, initialEt, kmToWorld } =
      initRuntimeConfigRef.current

    const session = new AbortController()
    const { signal } = session
    const reportStartupError = (error: unknown) => {
      const details = error instanceof Error ? error.message : String(error)
      setSceneStartupError(`Could not load ${definition.title}. ${details}`)
      console.error(`Scene "${definition.id}" startup failed`, error)
    }

    const pickables: THREE.Mesh[] = []

    // Focus helpers are only enabled in interactive mode, but we keep the
    // variables in outer scope so scene updates can cancel tweens / adjust zoom.
    let cancelFocusTween: (() => void) | undefined
    let focusOn: ((nextTarget: THREE.Vector3, opts?: { radius?: number; immediate?: boolean }) => void) | undefined

    let interactions: SceneInteractions | null = null
    let spiceSceneRuntime: SpiceSceneRuntime | null = null

    const hudApi = {
      enabled: () => latestUiRef.current.showRenderHud,
      getFocusBodyLabel: () => String(latestUiRef.current.focusBody),
      setStats: (next: RenderHudStats) => setHudStats(next),
    }

    let three: ThreeRuntime
    try {
      three = createThreeRuntime({
        canvas,
        container,
        isE2e,
        enableLogDepth,
        sky: definition.viewer.sky ?? { seed: starSeed },
        animatedSky,
        twinkleEnabled,
        starPostprocess: {
          mode: initRuntimeConfigRef.current.sunPostprocessMode,
          exposure: initRuntimeConfigRef.current.sunExposure,
          toneMap: initRuntimeConfigRef.current.sunToneMap,
          bloom: {
            threshold: initRuntimeConfigRef.current.sunBloomThreshold,
            strength: initRuntimeConfigRef.current.sunBloomStrength,
            radius: initRuntimeConfigRef.current.sunBloomRadius,
            resolutionScale: initRuntimeConfigRef.current.sunBloomResolutionScale,
          },
        },
        skyAnimationActiveRef,
        orbitUp: definition.viewer.orbitUp,
        initialFocusBody: latestUiRef.current.focusBody,
        initialCameraFovDeg: latestUiRef.current.cameraFovDeg,
        getHomePresetState: (id) => definition.viewer.homePoses.get(String(id)) ?? null,
        hud: () => hudApi,
      })
    } catch (error) {
      reportStartupError(error)
      return
    }

    rendererRuntimeRef.current = three
    rendererRef.current = three.renderer
    sceneRef.current = three.scene
    cameraRef.current = three.camera
    controllerRef.current = three.controller
    invalidateRef.current = three.invalidate
    renderOnceRef.current = three.renderOnce

    // Capture the initial radius (planetary default) so switching back to the
    // planetary scale preset can reliably restore the original zoom.
    if (initialPlanetaryRadiusRef.current == null) {
      initialPlanetaryRadiusRef.current = three.controller.radius
    }

    // Expose resetLookOffset to keyboard controls
    resetLookOffsetRef.current = () => {
      three.controller.resetLookOffset()
      three.controller.applyToCamera(three.camera)
      three.invalidate()
    }

    // Auto-zoom target radius when focusing bodies.
    // Clamp to the controller's zoom limits so focus animations and manual zoom
    // behavior always agree.
    const computeFocusRadius = (radiusWorld: number) =>
      THREE.MathUtils.clamp(
        radiusWorld * focusDistanceMultiplier,
        three.controller.minRadius,
        three.controller.maxRadius,
      )

    if (!isE2e) {
      interactions = installSceneInteractions({
        canvas,
        camera: three.camera,
        controller: three.controller,
        pickables,
        invalidate: three.invalidate,
        renderOnce: three.renderOnce,
        computeFocusRadius,
        sceneBodyIds: new Set(definition.bodies.map((body) => body.id)),
        setFocusBody,
        setSelectedBody: (body) => setSelectedBody(body),
        selectedBodyIdRef,
        selectionOverlay: three.selectionOverlay,
        panModeEnabledRef,
        lookModeEnabledRef,
        isDisposed: () => signal.aborted,
      })

      cancelFocusTween = interactions.cancelFocusTween
      focusOn = interactions.focusOn

      cancelFocusTweenRef.current = cancelFocusTween
      selectBodyRef.current = interactions.selectBody

      // Expose focusOn to the keyboard controls via ref
      focusOnOriginRef.current = () => {
        // Focus on the origin (the currently focused body's position in the scene)
        // Since we rebase positions around the focus body, origin is always (0,0,0)
        const originTarget = new THREE.Vector3(0, 0, 0)
        focusOn?.(originTarget, {
          radius: three.controller.radius, // Keep current zoom level
        })
      }
    }

    const disposeSession = () => {
      if (signal.aborted) return
      sceneReadyRef.current = false
      session.abort()

      spiceSceneRuntime?.dispose()
      spiceSceneRuntime = null

      interactions?.dispose()
      interactions = null

      three.dispose()
      rendererRuntimeRef.current = null

      controllerRef.current = null
      cameraRef.current = null
      sceneRef.current = null
      rendererRef.current = null
      invalidateRef.current = null
      renderOnceRef.current = null
      cancelFocusTweenRef.current = null
      selectBodyRef.current = null
      focusOnOriginRef.current = null
      resetLookOffsetRef.current = null

      updateSceneRef.current = null
    }

    void (async () => {
      try {
        const runtime = await initSpiceSceneRuntime({
          definition,
          initialFocusId: initRuntimeConfigRef.current.snapshot?.focusBody ?? definition.viewer.initialFocusId,
          isE2e,
          initialEt,
          timeStore,
          signal,
          scene: three.scene,
          camera: three.camera,
          controller: three.controller,
          container,
          pickables,
          kmToWorld,
          sunOcclusionMarginRad,
          computeFocusRadius,
          cancelFocusTween,
          focusOn,
          resetLookOffset: () => three.controller.resetLookOffset(),
          initialControllerStateRef,
          skipAutoZoomForNextFocusBodyRef,
          selectedBodyIdRef,
          invalidate: three.invalidate,
        })

        signal.throwIfAborted()

        spiceSceneRuntime = runtime

        three.setAfterRender(() => {
          spiceSceneRuntime?.afterRender()
          skyDestination.current?.update(three.camera, pickables)
        })
        three.setOnDrawingBufferResize(runtime.onDrawingBufferResize)

        updateSceneRef.current = runtime.updateScene

        // Surface framing needs the viewport aspect before the first focus.
        if (surfaceHome) three.resize()
        const bootSnapshot = initRuntimeConfigRef.current.snapshot
        if (bootSnapshot) {
          await applySceneSnapshot(bootSnapshot)
        } else {
          await runtime.updateScene({ etSec: timeStore.getState().etSec, ...latestUiRef.current }, { required: true })
        }
        signal.throwIfAborted()

        three.resize()
        three.controller.applyToCamera(three.camera)
        three.renderOnce()
        three.beginFocus()
        runtime.startBackgroundLoads()

        // -------------------------------------------------------------------
        // E2E API: phase 0 guardrails for appearance iteration
        // -------------------------------------------------------------------
        // Note: this runs only in `?e2e=1` mode, and does not affect runtime visuals.
        if (isE2e) {
          type CameraPreset = 'sun-close' | 'sun-medium' | 'sun-far'

          const SUN_CAMERA_PRESETS: Record<CameraPreset, { radius: number; yaw: number; pitch: number }> = {
            // Sun radius is ~0.696 world units with `kmToWorld=1e-6`.
            // These distances keep the sun comfortably within a 50° FOV.
            'sun-close': { radius: 2.0, yaw: 0.85, pitch: 0.35 },
            'sun-medium': { radius: 6.0, yaw: 0.85, pitch: 0.35 },
            'sun-far': { radius: 18.0, yaw: 0.85, pitch: 0.35 },
          }

          let lastPerfSample: {
            cpuFrameMs: number
            drawCalls: number
            triangles: number
            textures: number
          } | null = null

          const nextAnimationFrame = () => new Promise<void>((resolve) => requestAnimationFrame(() => resolve()))

          const renderNTimes = async (n: number) => {
            // In CI we occasionally observed Playwright screenshots taken before
            // async textures were fully uploaded/visible. Clamp to at least one
            // render, then synchronously wait for GPU completion for determinism.
            //
            // Note: this is e2e-only (installed only in `?e2e=1` mode) and should
            // not impact production runtime behavior.
            const count = Math.max(1, Number.isFinite(n) ? Math.floor(n) : 1)
            for (let i = 0; i < count; i++) {
              three.renderOnce()
              // Allow the browser to advance a frame so async texture uploads/effects
              // have a chance to settle before the next forced render.
              await nextAnimationFrame()
            }

            // Best-effort bounded GPU sync to stabilize golden screenshot capture timing.
            // Avoid `gl.finish()` here; it can hang indefinitely in some environments.
            const gl = three.renderer.getContext()

            const isWebGL2 = typeof WebGL2RenderingContext !== 'undefined' && gl instanceof WebGL2RenderingContext
            if (isWebGL2) {
              const gl2 = gl as WebGL2RenderingContext
              const sync = gl2.fenceSync(gl2.SYNC_GPU_COMMANDS_COMPLETE, 0)
              gl2.flush()

              if (sync) {
                const startMs = performance.now()
                const MAX_FRAMES = 30
                const MAX_MS = 500

                for (let frames = 0; frames < MAX_FRAMES; frames++) {
                  const status = gl2.clientWaitSync(sync, 0, 0)
                  if (status === gl2.ALREADY_SIGNALED || status === gl2.CONDITION_SATISFIED) break

                  if (performance.now() - startMs > MAX_MS) break
                  await nextAnimationFrame()
                }

                gl2.deleteSync(sync)
              }
            } else {
              // WebGL1 fallback: flush and yield a couple frames to let uploads settle.
              gl.flush()
              await nextAnimationFrame()
              await nextAnimationFrame()
            }
          }

          const samplePerfCounters = () => {
            const t0 = performance.now()
            three.renderOnce()
            const t1 = performance.now()

            const info = three.renderer.info
            lastPerfSample = {
              cpuFrameMs: t1 - t0,
              drawCalls: info.render.calls,
              triangles: info.render.triangles,
              textures: info.memory.textures,
            }

            return lastPerfSample
          }

          const lockDeterministicLighting = () => {
            // Scene lighting is controlled via UI state (even though the UI knobs
            // are currently not exposed). Lock these values explicitly so future
            // tuning does not silently invalidate golden images.
            const etSec = timeStore.getState().etSec
            updateSceneRef.current?.({
              etSec,
              ...latestUiRef.current,
              ambientLightIntensity: 0.2,
              sunLightIntensity: 2.0,
            })
          }

          const setCameraPreset = (preset: CameraPreset) => {
            // Ensure we are rebased around the Sun so the camera target at origin
            // is always the Sun's center.
            const etSec = timeStore.getState().etSec
            updateSceneRef.current?.({
              etSec,
              ...latestUiRef.current,
              focusBody: definition.primaryLight.bodyId,
            })

            const { radius, yaw, pitch } = SUN_CAMERA_PRESETS[preset]
            three.controller.restore({
              target: new THREE.Vector3(0, 0, 0),
              radius,
              yaw,
              pitch,
              lookYaw: 0,
              lookPitch: 0,
              lookRoll: 0,
            })
            three.controller.applyToCamera(three.camera)

            // Render synchronously so Playwright can capture immediately.
            three.renderOnce()
          }

          const api = window.__tspice_viewer__e2e
          if (!api) throw new Error('e2e API not initialized: __tspice_viewer__e2e')

          if (import.meta.env.DEV) {
            api.sampleBodyLighting = async (bodyId, focusId) => {
              await runtime.updateScene(
                { ...latestUiRef.current, etSec: timeStore.getState().etSec, focusBody: focusId },
                { required: true },
              )
              const body = pickables.find((mesh) => mesh.userData.bodyId === bodyId)
              const star = pickables.find((mesh) => mesh.userData.bodyId === definition.primaryLight.bodyId)
              if (!body || !star) throw new Error('Lighting probe bodies are unavailable')
              return sampleBodyLighting({ renderer: three.renderer, scene: three.scene, body, star })
            }
          }
          api.setCameraPreset = setCameraPreset
          api.lockDeterministicLighting = lockDeterministicLighting
          api.renderNTimes = renderNTimes
          api.samplePerfCounters = samplePerfCounters
          api.getLastPerfCounters = () => lastPerfSample
        }

        // Signals to Playwright tests that the WebGL scene has been rendered.
        sceneReadyRef.current = true
        setSpiceClient(runtime.spice)
        markTspiceViewerRenderedScene({ isE2e })
      } catch (error) {
        if (signal.aborted) return
        reportStartupError(error)
        disposeSession()
      }
    })()

    return disposeSession
  }, [applySceneSnapshot, surfaceHome, timeStore])

  // Swap the background elements in-place when toggled.
  useEffect(() => {
    rendererRuntimeRef.current?.updateSky({ animatedSky, twinkleEnabled, isE2e })
  }, [animatedSky, twinkleEnabled, isE2e])

  // Live-tune Sun postprocessing in-place (no reload / query params).
  useEffect(() => {
    if (isE2e) return

    rendererRuntimeRef.current?.updateStarPostprocess({
      exposure: sunPostprocessExposure,
      toneMap: sunPostprocessToneMap,
      bloom: {
        threshold: sunPostprocessBloomThreshold,
        strength: sunPostprocessBloomStrength,
        radius: sunPostprocessBloomRadius,
        resolutionScale: sunPostprocessBloomResolutionScale,
      },
    })
  }, [
    isE2e,
    sunPostprocessExposure,
    sunPostprocessToneMap,
    sunPostprocessBloomThreshold,
    sunPostprocessBloomStrength,
    sunPostprocessBloomRadius,
    sunPostprocessBloomResolutionScale,
  ])

  // Lightweight RAF loop for sky animation (twinkle and/or skydome shader).
  useEffect(() => {
    skyAnimationActiveRef.current = skyAnimationActive

    if (!skyAnimationActive) return

    let frame: number | null = null
    const tick = (t: number) => {
      if (!skyAnimationActiveRef.current) return
      renderOnceRef.current?.(t)
      frame = window.requestAnimationFrame(tick)
    }

    frame = window.requestAnimationFrame(tick)
    return () => {
      if (frame != null) window.cancelAnimationFrame(frame)
    }
  }, [skyAnimationActive])

  return (
    <div ref={containerRef} className="scene">
      {!isE2e && spiceClient ? (
        <div className={`sceneOverlay ${overlayOpen ? 'sceneOverlayOpen' : 'sceneOverlayCollapsed'}`}>
          {/* Header: Collapse toggle on left, title, help + mobile-only Look/Pan on right */}
          <div className="sceneOverlayHeader">
            <button
              className="sceneOverlayToggle"
              ref={controlsButton}
              onClick={() => setOverlayOpen((v) => !v)}
              type="button"
              aria-expanded={overlayOpen}
              aria-controls="scene-overlay-body"
              aria-label={overlayOpen ? 'Collapse controls' : 'Expand controls'}
            >
              {overlayOpen ? '▲' : '▼'}
            </button>

            <div className="sceneOverlayHeaderTitle">CONTROLS</div>

            <div className="sceneOverlayHeaderActions">
              <button
                className="helpButton"
                onClick={() => setHelpOpen(true)}
                type="button"
                aria-label="Orrery help"
                title="Help (?)"
              >
                ?
              </button>
              {/* Mobile-only look/pan lock buttons */}
              <button
                className={`sceneOverlayButton mobileOnly ${lookModeEnabled ? 'sceneOverlayButtonActive' : ''}`}
                aria-pressed={lookModeEnabled}
                onClick={() => setLookModeEnabled((v) => !v)}
                type="button"
                title="When enabled, 1-finger drag does free-look instead of orbit"
              >
                Look
              </button>
              <button
                className={`sceneOverlayButton mobileOnly ${panModeEnabled ? 'sceneOverlayButtonActive' : ''}`}
                aria-pressed={panModeEnabled}
                onClick={() => setPanModeEnabled((v) => !v)}
                type="button"
                title="When enabled, 1-finger drag pans instead of orbiting"
              >
                Pan
              </button>
            </div>
          </div>

          {overlayOpen ? (
            <div id="scene-overlay-body" className="sceneOverlayBody">
              <div className="advancedPanel">
                <div className="advancedTabs" role="tablist" aria-label="Controls panes">
                  {panes.map((pane, index) => {
                    const tabId = `${controlsTabsId}-tab-${pane.id}`
                    const panelId = `${controlsTabsId}-panel-${pane.id}`

                    return (
                      <button
                        key={pane.id}
                        id={tabId}
                        className={`advancedTab ${advancedPane === pane.id ? 'advancedTabActive' : ''}`}
                        type="button"
                        role="tab"
                        aria-selected={advancedPane === pane.id}
                        aria-controls={panelId}
                        tabIndex={advancedPane === pane.id ? 0 : -1}
                        onClick={() => setAdvancedPane(pane.id)}
                        onKeyDown={(event) => {
                          const moves: Partial<Record<string, number>> = {
                            ArrowRight: index + 1,
                            ArrowLeft: index - 1,
                            Home: 0,
                            End: panes.length - 1,
                          }
                          const next = moves[event.key]
                          if (next == null) return
                          event.preventDefault()
                          event.stopPropagation()
                          const id = panes[(next + panes.length) % panes.length].id
                          setAdvancedPane(id)
                          document.getElementById(`${controlsTabsId}-tab-${id}`)?.focus()
                        }}
                      >
                        {pane.tabLabel}
                      </button>
                    )
                  })}
                </div>

                {atlasOpen && homeSystem ? (
                  <div
                    className="atlasPane"
                    role="tabpanel"
                    id={`${controlsTabsId}-panel-atlas`}
                    aria-labelledby={`${controlsTabsId}-tab-atlas`}
                  >
                    <Suspense fallback={<div role="status">Opening star atlas…</div>}>
                      <StarAtlas
                        home={homeSystem}
                        guide={atlasGuide}
                        setGuide={setAtlasGuide}
                        helpOpen={helpOpen}
                        onHelp={() => setHelpOpen(true)}
                        onClose={() => {
                          setOverlayOpen(false)
                          controlsButton.current?.focus()
                        }}
                      />
                    </Suspense>
                  </div>
                ) : (
                  <div className="advancedPaneHeader">
                    <div className="advancedPaneTitle">{activeAdvancedPane.title}</div>
                    <div className="advancedPaneSummary">{activeAdvancedPane.summary}</div>
                  </div>
                )}

                {/* Pane: SCALE */}
                {advancedPane === 'scale' ? (
                  <div
                    className="advancedGroup"
                    role="tabpanel"
                    id={`${controlsTabsId}-panel-scale`}
                    aria-labelledby={`${controlsTabsId}-tab-scale`}
                  >
                    <div className="controlsSection">
                      <div className="advancedSlider">
                        <span className="advancedSliderLabel advancedControlLabel">
                          <span>Presets</span>
                          <AdvancedHelpButton topic="scalePresets" onOpen={setAdvancedHelpTopic} />
                        </span>
                        <div style={{ flex: 1, display: 'flex', gap: 6 }}>
                          <button
                            className={`advancedTab ${scalePreset === 'planetary' ? 'advancedTabActive' : ''}`}
                            type="button"
                            aria-pressed={scalePreset === 'planetary'}
                            onClick={() => applyScalePreset('planetary')}
                            title="Planetary scale preset"
                          >
                            planetary
                          </button>
                          <button
                            className={`advancedTab ${scalePreset === 'solar' ? 'advancedTabActive' : ''}`}
                            type="button"
                            aria-pressed={scalePreset === 'solar'}
                            onClick={() => applyScalePreset('solar')}
                            title="Solar scale preset"
                          >
                            solar
                          </button>
                        </div>
                        <span className="advancedSliderValue" />
                      </div>
                    </div>

                    <div className="advancedDivider" />

                    <div className="advancedSlider">
                      <span className="advancedSliderLabel advancedControlLabel">
                        <span>Planet Scale</span>
                        <AdvancedHelpButton topic="planetScale" onOpen={setAdvancedHelpTopic} />
                      </span>
                      <input
                        type="range"
                        min={0}
                        max={PLANET_SCALE_SLIDER_MAX}
                        step={1}
                        value={planetScaleSlider}
                        onChange={(e) => setPlanetScaleSlider(Number(e.target.value))}
                      />
                      <span className="advancedSliderValue">{formatScaleMultiplier(planetScaleMultiplier)}×</span>
                    </div>

                    <div className="advancedSlider">
                      <span className="advancedSliderLabel advancedControlLabel">
                        <span>Star Scale</span>
                        <AdvancedHelpButton topic="sunScale" onOpen={setAdvancedHelpTopic} />
                      </span>
                      <input
                        type="range"
                        min={1}
                        max={20}
                        step={1}
                        value={sunScaleMultiplier}
                        onChange={(e) => setSunScaleMultiplier(Number(e.target.value))}
                      />
                      <span className="advancedSliderValue">{sunScaleMultiplier}×</span>
                    </div>

                    <div className="advancedSlider">
                      <span className="advancedSliderLabel advancedControlLabel">
                        <span>Zoom</span>
                        <AdvancedHelpButton topic="zoom" onOpen={setAdvancedHelpTopic} />
                      </span>
                      <input
                        type="range"
                        min={0}
                        max={100}
                        step={0.5}
                        value={zoomSlider}
                        onChange={handleZoomSliderInput}
                        onPointerDown={() => {
                          zoomSliderDraggingRef.current = true
                        }}
                        onPointerUp={() => {
                          zoomSliderDraggingRef.current = false
                          flushZoomSlider()
                        }}
                        onPointerCancel={() => {
                          zoomSliderDraggingRef.current = false
                          flushZoomSlider()
                        }}
                        onBlur={() => {
                          zoomSliderDraggingRef.current = false
                          flushZoomSlider()
                        }}
                        onKeyUp={() => flushZoomSlider()}
                      />
                      <span className="advancedSliderValue">{formatZoomSliderPercent(zoomSlider)}</span>
                    </div>

                    <div className="advancedDivider" />

                    <div className="advancedSlider">
                      <span className="advancedSliderLabel advancedControlLabel">
                        <span>Camera FOV</span>
                        <AdvancedHelpButton topic="cameraFov" onOpen={setAdvancedHelpTopic} />
                      </span>
                      <input
                        type="range"
                        min={30}
                        max={90}
                        step={1}
                        value={cameraFovDeg}
                        onChange={(e) => setCameraFovDeg(Number(e.target.value))}
                      />
                      <span className="advancedSliderValue">{cameraFovDeg}°</span>
                    </div>
                  </div>
                ) : null}

                {/* Pane: ORBITS */}
                {advancedPane === 'orbits' ? (
                  <div
                    className="advancedGroup"
                    role="tabpanel"
                    id={`${controlsTabsId}-panel-orbits`}
                    aria-labelledby={`${controlsTabsId}-tab-orbits`}
                  >
                    <label className="asciiCheckbox">
                      <input
                        className="asciiCheckboxInput"
                        type="checkbox"
                        checked={orbitPathsEnabled}
                        onChange={(e) => setOrbitPathsEnabled(e.target.checked)}
                      />
                      <span className="asciiCheckboxBox" aria-hidden="true" />
                      <span className="asciiCheckboxLabel">Orbit Paths</span>
                    </label>

                    <fieldset
                      disabled={!orbitPathsEnabled}
                      className={`advancedFieldset ${!orbitPathsEnabled ? 'advancedFieldsetDisabled' : ''}`}
                    >
                      <div className="advancedSlider">
                        <span className="advancedSliderLabel advancedControlLabel">
                          <span>Orbit Line Width</span>
                          <AdvancedHelpButton topic="orbitLineWidth" onOpen={setAdvancedHelpTopic} />
                        </span>
                        <input
                          type="range"
                          min={0.5}
                          max={10}
                          step={0.1}
                          value={orbitLineWidthPx}
                          onChange={(e) => setOrbitLineWidthPx(Number(e.target.value))}
                        />
                        <span className="advancedSliderValue">{orbitLineWidthPx.toFixed(1)}px</span>
                      </div>

                      <div className="advancedSlider">
                        <span className="advancedSliderLabel advancedControlLabel">
                          <span>Samples / Orbit</span>
                          <AdvancedHelpButton topic="orbitSamples" onOpen={setAdvancedHelpTopic} />
                        </span>
                        <input
                          type="range"
                          min={32}
                          max={2048}
                          step={32}
                          value={orbitSamplesPerOrbit}
                          onChange={(e) => setOrbitSamplesPerOrbit(Number(e.target.value))}
                        />
                        <span className="advancedSliderValue">{orbitSamplesPerOrbit}</span>
                      </div>

                      <div className="advancedSlider">
                        <span className="advancedSliderLabel advancedControlLabel">
                          <span>Max Orbit Points</span>
                          <AdvancedHelpButton topic="orbitMaxPoints" onOpen={setAdvancedHelpTopic} />
                        </span>
                        <input
                          type="number"
                          min={256}
                          step={256}
                          value={orbitMaxTotalPoints}
                          onChange={(e) => setOrbitMaxTotalPoints(Number(e.target.value))}
                        />
                      </div>
                    </fieldset>
                  </div>
                ) : null}

                {/* Pane: TIME */}
                {advancedPane === 'time' ? (
                  <div
                    className="advancedGroup"
                    role="tabpanel"
                    id={`${controlsTabsId}-panel-time`}
                    aria-labelledby={`${controlsTabsId}-tab-time`}
                  >
                    {/* Playback controls: UTC/ET display, scrubber, buttons, rate */}
                    <PlaybackControls
                      timeStore={timeStore}
                      spice={spiceClient}
                      getDefaultResumeRateSecPerSec={getDefaultResumeRateSecPerSec}
                    />

                    <div className="advancedDivider" />

                    <div className="advancedSlider">
                      <span className="advancedSliderLabel advancedControlLabel">
                        <span>Quantum (s)</span>
                        <AdvancedHelpButton topic="quantum" onOpen={setAdvancedHelpTopic} />
                      </span>
                      <input type="number" min={0.001} step={0.01} value={quantumSec} onChange={handleQuantumChange} />
                      <span className="advancedSliderValue" />
                    </div>
                  </div>
                ) : null}

                {/* Pane: GUIDES */}
                {advancedPane === 'guides' ? (
                  <div
                    className="advancedGroup"
                    role="tabpanel"
                    id={`${controlsTabsId}-panel-guides`}
                    aria-labelledby={`${controlsTabsId}-tab-guides`}
                  >
                    <div className="controlsSection">
                      <div className="focusRow">
                        <span className="focusLabel">Focus:</span>
                        <select
                          className="focusSelect"
                          aria-label="Focus"
                          value={String(focusBody)}
                          onChange={(e) => {
                            setFocusBody(e.target.value)
                          }}
                        >
                          {focusOptions.map((b) => (
                            <option key={b.id} value={b.id}>
                              {b.style.label ?? b.id}
                            </option>
                          ))}
                        </select>
                        {bodiesById.get(focusBody)?.research && (
                          <button
                            className={`btn ${selectedBody === focusBody ? 'btn--active' : ''}`}
                            type="button"
                            aria-pressed={selectedBody === focusBody}
                            onClick={() => selectBodyRef.current?.(selectedBody === focusBody ? null : focusBody)}
                            onKeyDown={(event) => {
                              if (event.key === ' ') event.stopPropagation()
                            }}
                          >
                            Inspect
                          </button>
                        )}
                      </div>

                      <button
                        className={`asciiBtn asciiBtnWide ${focusBody === starId ? 'asciiBtnDisabled' : ''}`}
                        type="button"
                        onClick={refocusSun}
                        disabled={focusBody === starId}
                        title={`Refocus on ${starLabel}`}
                      >
                        <span className="asciiBtnBracket">[</span>
                        <span className="asciiBtnContent">
                          {focusBody === starId ? 'Focused on' : 'Focus'} {starLabel}
                        </span>
                        <span className="asciiBtnBracket">]</span>
                      </button>
                    </div>

                    <div className="advancedDivider" />

                    <label className="asciiCheckbox">
                      <input
                        className="asciiCheckboxInput"
                        type="checkbox"
                        checked={labelsEnabled}
                        onChange={(e) => setLabelsEnabled(e.target.checked)}
                      />
                      <span className="asciiCheckboxBox" aria-hidden="true" />
                      <span className="asciiCheckboxLabel">Labels</span>
                    </label>

                    <div className="advancedCheckboxWithHelp">
                      <label className="asciiCheckbox">
                        <input
                          className="asciiCheckboxInput"
                          type="checkbox"
                          checked={labelOcclusionEnabled}
                          onChange={(e) => setLabelOcclusionEnabled(e.target.checked)}
                        />
                        <span className="asciiCheckboxBox" aria-hidden="true" />
                        <span className="asciiCheckboxLabel">Label Occlusion</span>
                      </label>
                      <AdvancedHelpButton topic="labelOcclusion" onOpen={setAdvancedHelpTopic} />
                    </div>

                    <div className="advancedCheckboxWithHelp">
                      <label className="asciiCheckbox">
                        <input
                          className="asciiCheckboxInput"
                          type="checkbox"
                          checked={showBodyFixedAxes}
                          onChange={(e) => setShowBodyFixedAxes(e.target.checked)}
                        />
                        <span className="asciiCheckboxBox" aria-hidden="true" />
                        <span className="asciiCheckboxLabel">Body-fixed Axes</span>
                      </label>
                      <AdvancedHelpButton topic="bodyFixedAxes" onOpen={setAdvancedHelpTopic} />
                    </div>

                    <div className="advancedCheckboxWithHelp">
                      <label className="asciiCheckbox">
                        <input
                          className="asciiCheckboxInput"
                          type="checkbox"
                          checked={showJ2000Axes}
                          onChange={(e) => setShowJ2000Axes(e.target.checked)}
                        />
                        <span className="asciiCheckboxBox" aria-hidden="true" />
                        <span className="asciiCheckboxLabel">{definition.coordinates.frame} Axes</span>
                      </label>
                      <AdvancedHelpButton topic="j2000Axes" onOpen={setAdvancedHelpTopic} />
                    </div>
                  </div>
                ) : null}

                {/* Pane: SYSTEM */}
                {advancedPane === 'system' ? (
                  <div
                    className="advancedGroup"
                    role="tabpanel"
                    id={`${controlsTabsId}-panel-system`}
                    aria-labelledby={`${controlsTabsId}-tab-system`}
                  >
                    <div className="advancedSubsection">
                      <div className="advancedSubsectionHeader">
                        <div className="advancedSubsectionTitle">Performance</div>
                        <div className="advancedSubsectionSummary">
                          Optional effects and overlays that may impact FPS or battery.
                        </div>
                      </div>

                      <div className="advancedCheckboxWithHelp">
                        <label className="asciiCheckbox">
                          <input
                            className="asciiCheckboxInput"
                            type="checkbox"
                            checked={animatedSky}
                            onChange={(e) => setAnimatedSky(e.target.checked)}
                          />
                          <span className="asciiCheckboxBox" aria-hidden="true" />
                          <span className="asciiCheckboxLabel">Milky Way</span>
                        </label>
                        <AdvancedHelpButton topic="animatedSky" onOpen={setAdvancedHelpTopic} />
                      </div>

                      <div className="advancedCheckboxWithHelp">
                        <label className="asciiCheckbox">
                          <input
                            className="asciiCheckboxInput"
                            type="checkbox"
                            checked={skyTwinkle}
                            onChange={(e) => setSkyTwinkle(e.target.checked)}
                          />
                          <span className="asciiCheckboxBox" aria-hidden="true" />
                          <span className="asciiCheckboxLabel">Sky Twinkle</span>
                        </label>
                        <AdvancedHelpButton topic="skyTwinkle" onOpen={setAdvancedHelpTopic} />
                      </div>

                      <div className="advancedDivider" />

                      <div className="advancedCheckboxWithHelp">
                        <label className="asciiCheckbox">
                          <input
                            className="asciiCheckboxInput"
                            type="checkbox"
                            checked={showRenderHud}
                            onChange={(e) => setShowRenderHud(e.target.checked)}
                          />
                          <span className="asciiCheckboxBox" aria-hidden="true" />
                          <span className="asciiCheckboxLabel">Render HUD</span>
                        </label>
                        <AdvancedHelpButton topic="renderHud" onOpen={setAdvancedHelpTopic} />
                      </div>
                    </div>

                    <div className="advancedDivider" />

                    <div className="advancedSubsection">
                      <div className="advancedSubsectionHeader">
                        <div className="advancedSubsectionTitle">State</div>
                        <div className="advancedSubsectionSummary">
                          Generate a shareable `/&lt;payload&gt;` snapshot URL from the current scene state.
                        </div>
                      </div>

                      <div className="controlsSection">
                        <button
                          className="asciiBtn asciiBtnWide"
                          type="button"
                          onClick={handleCreateSnapshotUrl}
                          title="Capture the current scene state and generate a shareable URL"
                        >
                          <span className="asciiBtnBracket">[</span>
                          <span className="asciiBtnContent">Create snapshot URL</span>
                          <span className="asciiBtnBracket">]</span>
                        </button>
                      </div>

                      <div className="advancedSnapshotUrlBlock">
                        <span className="advancedSnapshotUrlLabel">Generated URL</span>
                        <code className="advancedSnapshotUrlValue">
                          {snapshotShareState.generatedUrl ?? 'No snapshot URL generated yet.'}
                        </code>
                      </div>

                      <div className="advancedSnapshotCopyRow">
                        <button
                          className="advancedTab"
                          type="button"
                          onClick={() => {
                            void handleCopySnapshotUrl()
                          }}
                          disabled={!snapshotShareState.generatedUrl}
                        >
                          {snapshotShareState.copyStatus === 'copied' ? 'Copied' : 'Copy'}
                        </button>
                        <span
                          className={`advancedSnapshotCopyStatus ${snapshotShareState.copyStatus === 'copy_failed' ? 'advancedSnapshotCopyStatusError' : ''}`}
                          role="status"
                          aria-live="polite"
                        >
                          {!snapshotShareState.generatedUrl
                            ? 'Generate a snapshot URL to enable copy.'
                            : snapshotShareState.copyStatus === 'copied'
                              ? 'Copied to clipboard.'
                              : snapshotShareState.copyStatus === 'copy_failed'
                                ? 'Copy failed. Copy manually.'
                                : 'Ready to copy.'}
                        </span>
                      </div>
                    </div>
                  </div>
                ) : null}

                {/* Pane: RENDERING */}
                {advancedPane === 'rendering' ? (
                  <div
                    className="advancedGroup"
                    role="tabpanel"
                    id={`${controlsTabsId}-panel-rendering`}
                    aria-labelledby={`${controlsTabsId}-tab-rendering`}
                  >
                    <div className="controlsSection">
                      <button
                        className="asciiBtn asciiBtnWide"
                        type="button"
                        onClick={() => {
                          setSunPostprocessExposure(sunExposure)
                          setSunPostprocessToneMap(sunToneMap)
                          setSunPostprocessBloomThreshold(sunBloomThreshold)
                          setSunPostprocessBloomStrength(sunBloomStrength)
                          setSunPostprocessBloomRadius(sunBloomRadius)
                          setSunPostprocessBloomResolutionScale(sunBloomResolutionScale)
                          setAmbientLightIntensity(AMBIENT_LIGHT_INTENSITY_DEFAULT)
                          setSunLightIntensity(SUN_LIGHT_INTENSITY_DEFAULT)
                          setSunEmissiveIntensity(SUN_EMISSIVE_INTENSITY_DEFAULT)
                          setSunEmissiveColor(SUN_EMISSIVE_COLOR_DEFAULT)
                        }}
                        title="Reset rendering settings"
                      >
                        <span className="asciiBtnBracket">[</span>
                        <span className="asciiBtnContent">Reset</span>
                        <span className="asciiBtnBracket">]</span>
                      </button>
                    </div>

                    <div className="advancedDivider" />

                    <div className="advancedSlider">
                      <span className="advancedSliderLabel">Exposure</span>
                      <input
                        type="range"
                        min={0}
                        max={10}
                        step={0.01}
                        value={sunPostprocessExposure}
                        onChange={(e) => setSunPostprocessExposure(Number(e.target.value))}
                      />
                      <span className="advancedSliderValue">{sunPostprocessExposure.toFixed(2)}</span>
                    </div>

                    <div className="advancedSlider">
                      <span className="advancedSliderLabel">Tone map</span>
                      <select
                        className="focusSelect"
                        value={sunPostprocessToneMap}
                        onChange={(e) => setSunPostprocessToneMap(e.target.value as typeof sunToneMap)}
                      >
                        <option value="none">none</option>
                        <option value="filmic">filmic</option>
                        <option value="acesLike">acesLike</option>
                      </select>
                      <span className="advancedSliderValue" />
                    </div>

                    <div className="advancedSlider">
                      <span className="advancedSliderLabel">Bloom threshold</span>
                      <input
                        type="range"
                        min={0}
                        max={5}
                        step={0.01}
                        value={sunPostprocessBloomThreshold}
                        onChange={(e) => setSunPostprocessBloomThreshold(Number(e.target.value))}
                      />
                      <span className="advancedSliderValue">{sunPostprocessBloomThreshold.toFixed(2)}</span>
                    </div>

                    <div className="advancedSlider">
                      <span className="advancedSliderLabel">Bloom strength</span>
                      <input
                        type="range"
                        min={0}
                        max={2}
                        step={0.01}
                        value={sunPostprocessBloomStrength}
                        onChange={(e) => setSunPostprocessBloomStrength(Number(e.target.value))}
                      />
                      <span className="advancedSliderValue">{sunPostprocessBloomStrength.toFixed(2)}</span>
                    </div>

                    <div className="advancedSlider">
                      <span className="advancedSliderLabel">Bloom radius</span>
                      <input
                        type="range"
                        min={0}
                        max={1}
                        step={0.01}
                        value={sunPostprocessBloomRadius}
                        onChange={(e) => setSunPostprocessBloomRadius(Number(e.target.value))}
                      />
                      <span className="advancedSliderValue">{sunPostprocessBloomRadius.toFixed(2)}</span>
                    </div>

                    <div className="advancedSlider">
                      <span className="advancedSliderLabel">Bloom res scale</span>
                      <input
                        type="range"
                        min={0.1}
                        max={1}
                        step={0.05}
                        value={sunPostprocessBloomResolutionScale}
                        onChange={(e) => setSunPostprocessBloomResolutionScale(Number(e.target.value))}
                      />
                      <span className="advancedSliderValue">{sunPostprocessBloomResolutionScale.toFixed(2)}</span>
                    </div>

                    <div className="advancedDivider" />

                    <div className="advancedSlider">
                      <span className="advancedSliderLabel">Ambient light</span>
                      <input
                        type="range"
                        min={0}
                        max={2}
                        step={0.01}
                        value={ambientLightIntensity}
                        onChange={(e) => setAmbientLightIntensity(Number(e.target.value))}
                      />
                      <span className="advancedSliderValue">{ambientLightIntensity.toFixed(2)}</span>
                    </div>

                    <div className="advancedSlider">
                      <span className="advancedSliderLabel">Star light</span>
                      <input
                        type="range"
                        min={0}
                        max={10}
                        step={0.1}
                        value={sunLightIntensity}
                        onChange={(e) => setSunLightIntensity(Number(e.target.value))}
                      />
                      <span className="advancedSliderValue">{sunLightIntensity.toFixed(1)}</span>
                    </div>

                    <div className="advancedSlider">
                      <span className="advancedSliderLabel">Star emissive</span>
                      <input
                        type="range"
                        min={0}
                        max={20}
                        step={0.1}
                        value={sunEmissiveIntensity}
                        onChange={(e) => setSunEmissiveIntensity(Number(e.target.value))}
                      />
                      <span className="advancedSliderValue">{sunEmissiveIntensity.toFixed(1)}</span>
                    </div>

                    <div className="advancedSlider">
                      <span className="advancedSliderLabel">Emissive color</span>
                      <div style={{ flex: 1, display: 'flex', gap: 8, alignItems: 'center' }}>
                        <input
                          type="color"
                          value={sunEmissiveColor}
                          onChange={(e) => setSunEmissiveColor(e.target.value)}
                          aria-label={`${starLabel} emissive color`}
                        />
                        <HexColorInput
                          label={`${starLabel} emissive hex`}
                          color={sunEmissiveColor}
                          onCommit={setSunEmissiveColor}
                        />
                      </div>
                      <span className="advancedSliderValue" />
                    </div>
                  </div>
                ) : null}
              </div>
            </div>
          ) : null}
        </div>
      ) : null}

      {/* Selection Inspector - shows when a body is selected */}
      {!isE2e && selectedBody && spiceClient ? (
        <SelectionInspector
          timeStore={timeStore}
          selectedBody={selectedBody}
          focusBody={focusBody}
          spice={spiceClient}
          bodiesById={bodiesById}
          observer={definition.coordinates.observer}
          observerLabel={definition.coordinates.observerLabel}
          frame={definition.coordinates.frame}
        />
      ) : null}

      {sceneStartupError && (
        <div className="sceneBootNotice" role="alert">
          {sceneStartupError}
        </div>
      )}

      {bootSnapshotNotice ? (
        <div className="sceneBootNotice" role="status" aria-live="polite">
          <span>{bootSnapshotNotice}</span>
          <button
            className="sceneBootNoticeDismiss"
            onClick={() => setBootSnapshotNotice(null)}
            type="button"
            aria-label="Dismiss snapshot notice"
          >
            ×
          </button>
        </div>
      ) : null}

      <canvas ref={canvasRef} className="sceneCanvas" />

      {!isE2e && homeSystem && destination && (
        <SkyDestination
          ref={skyDestination}
          home={homeSystem}
          destination={destination}
          onOpen={() => setOverlayOpen(false)}
        />
      )}
      {/* Render HUD overlays */}
      {showRenderHud && <RenderHud stats={hudStats} />}

      <InfoOverlay
        isOpen={advancedHelpTopic != null}
        title={advancedHelpTopic ? ADVANCED_HELP[advancedHelpTopic].title : ''}
        onClose={() => setAdvancedHelpTopic(null)}
      >
        {advancedHelpTopic ? (
          <>
            {ADVANCED_HELP[advancedHelpTopic].body.map((line, idx) => (
              <p key={idx}>{line}</p>
            ))}
          </>
        ) : null}
      </InfoOverlay>

      <HelpOverlay isOpen={helpOpen} definition={definition} onClose={() => setHelpOpen(false)} />
    </div>
  )
}
