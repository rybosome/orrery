import * as THREE from 'three'
import { OrbitControls } from 'three/examples/jsm/controls/OrbitControls.js'
import { createStarPostprocessing } from '../renderer/createStarPostprocessing.js'
import { parseSceneCanvasRuntimeConfigFromLocationSearch } from '../runtimeConfig/sceneCanvasRuntimeConfig.js'
import { createBodyMesh } from '../scene/BodyMesh.js'
import { RADIANCE_LAYER } from '../renderLayers.js'
import { VENUS_CLOUD_RADIUS_KM } from '../scenes/venus.js'
import { saturnLayers, type GiantLayer } from '../scene/GiantClouds.js'
import type { BodyAppearanceStyle } from '../scene/SceneModel.js'
import { SOL_SCENE } from '../scenes/sol.js'
import { TRAPPIST1_SCENE } from '../scenes/trappist1.js'

// Diagnostic paths in wet.glsl. Mode zero is the complete material.
const wetLayers = {
  upper: ['Upper cloud only', 6],
  lower: ['Lower cloud only', 7],
  cloudless: ['No clouds', 1],
  clear: ['No clouds or glint', 5],
  noGlint: ['No glint', 2],
  noShadows: ['No cloud shadows', 4],
  intrinsic: ['Intrinsic color', 10],
  water: ['Water mask', 11],
} as const

type Body = ReturnType<typeof createBodyMesh>
type Lighting = {
  etSec: number
  phase: number
  sunLongitude?: number
  sunLatitude?: number
  display: 'calibrated' | 'shipped' | 'neutral'
  layer: GiantLayer | keyof typeof wetLayers
}
type View = Lighting & {
  circulation?: 'shear' | 'rigid' | 'frozen'
  roll?: number
  sunDistanceKm?: number
  longitude: number
  latitude: number
  distance: number
  fov: number
  offsetX: number
  offsetY: number
}
type Config = Lighting & {
  body: string
  level: 'preview' | 'medium' | 'full'
  colorScale?: number
  files: Record<string, string>
}

const status = document.querySelector('#status')!
const error = document.querySelector('#error')!
const phase = document.querySelector<HTMLInputElement>('#phase')!
const time = document.querySelector<HTMLInputElement>('#time')!
const display = document.querySelector<HTMLSelectElement>('#display')!
const layer = document.querySelector<HTMLSelectElement>('#layer')!
const freeze = document.querySelector<HTMLButtonElement>('#freeze')!
const compare = document.querySelector<HTMLInputElement>('#compare')!
const canvas = document.querySelector('canvas')!
const preset = new URLSearchParams(location.search).get('view')
document.body.classList.toggle('capture', !!preset)

function fail(reason: unknown) {
  error.textContent = String(reason)
  document.body.dataset.state = 'error'
}

function polar(longitude: number, latitude: number) {
  const lon = THREE.MathUtils.degToRad(longitude)
  const lat = THREE.MathUtils.degToRad(latitude)
  return new THREE.Vector3(Math.cos(lon) * Math.cos(lat), Math.sin(lon) * Math.cos(lat), Math.sin(lat))
}

function start(config: Config) {
  const sceneConfig = [SOL_SCENE, TRAPPIST1_SCENE].find((entry) =>
    entry.bodies.some((body) => body.id.toUpperCase() === config.body),
  )
  const target = sceneConfig?.bodies.find((body) => body.id.toUpperCase() === config.body)
  if (!sceneConfig || !target) throw new Error('Unknown body ' + config.body)
  const { id: bodyId } = target
  const appearance: BodyAppearanceStyle = target.style.appearance
  const { figure, rings, giantClouds, wet, uranusWeather, venus } = appearance
  const radius = venus
    ? VENUS_CLOUD_RADIUS_KM / target.style.radiusKm
    : figure
      ? figure.equatorialRadiusKm / figure.meanRadiusKm
      : 1
  const ringedClouds = Boolean(config.files.beam || giantClouds?.maps.preview.beam)
  const giant = !!config.files.optics || !!giantClouds || !!venus
  const radiance = ringedClouds || !!venus || !!uranusWeather
  document.querySelector('h1')!.textContent = target.style.label ?? target.id
  const files = uranusWeather
    ? { level: config.level, fields: uranusWeather[config.level] ?? uranusWeather.preview }
    : giant
      ? { level: config.level, ...config.files }
      : config.files
  for (const [key, value] of Object.entries(files)) {
    const name = document.createElement('dt')
    name.textContent = key
    const file = document.createElement('dd')
    file.textContent = value
    document.querySelector('dl')!.append(name, file)
  }
  const layers = giant
    ? {
        ...(ringedClouds ? saturnLayers : {}),
        ...(venus
          ? {
              direct: 'Direct light',
              indirect: 'Diffuse deck',
              transmission: 'Sky transmission',
              ringShadow: 'Solar transmission',
            }
          : {}),
        deep: 'Deep cloud',
        upper: 'Upper cloud',
        haze: giantClouds?.profile === 'neptune' ? 'Deep attenuation' : 'Haze',
        clear: 'No haze',
        intrinsic: 'Intrinsic color',
        coverage: giantClouds?.profile === 'neptune' ? 'Cloud signal' : 'Coverage',
        opticalDepth: giantClouds?.profile === 'neptune' ? 'Haze field' : 'Optical depth',
      }
    : uranusWeather
      ? { clear: 'Weather only', rings: 'Rings alone', ringShadow: 'Cast shadow only' }
      : { clear: 'Surface only' }
  if (wet) {
    display.add(new Option('Neutral light', 'neutral'))
    for (const [key, [label]] of Object.entries(wetLayers)) layer.add(new Option(label, key))
  } else {
    for (const [key, label] of Object.entries(layers)) layer.add(new Option(label, key))
  }

  const renderer = new THREE.WebGLRenderer({
    canvas,
    logarithmicDepthBuffer: radiance,
    antialias: true,
    preserveDrawingBuffer: !!preset,
  })
  renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2))
  renderer.setClearColor(0x000000, 1)
  renderer.autoClear = false
  const scene = new THREE.Scene()
  const camera = new THREE.PerspectiveCamera(35, 1, 0.0001, 500)
  if (radiance) camera.layers.enable(RADIANCE_LAYER)
  camera.up.set(0, 0, 1)
  camera.position.set(0, -4.3, 0)
  const orbit = new OrbitControls(camera, canvas)
  orbit.enablePan = false
  orbit.minDistance = 1.001 * radius
  orbit.maxDistance = 400 * radius
  const { primaryLight, viewer } = sceneConfig
  const light = new THREE.PointLight(primaryLight.color, primaryLight.intensity, 0, 0)
  scene.add(light, new THREE.AmbientLight(0xffffff, viewer.ambientLightIntensity))
  const defaults = parseSceneCanvasRuntimeConfigFromLocationSearch('')
  let post: ReturnType<typeof createStarPostprocessing>
  let current: Body | undefined
  let reference: Body | undefined
  let displayed: Body | undefined
  const revisions = new WeakMap<Body, number>()
  let updating = false
  const longitude = venus
    ? 210.575
    : wet && target.focusLongitudeRad != null
      ? THREE.MathUtils.radToDeg(target.focusLongitudeRad)
      : -90
  const initial: View = {
    roll: venus ? 21 : 0,
    circulation: 'shear',
    sunDistanceKm: undefined,
    longitude: preset === 'far' ? longitude + 180 : longitude,
    latitude: venus ? 12.9628 : rings ? 18 : 0,
    distance: preset === 'detail' ? 1.6 : 4.3 * Math.max(1, (rings?.outerRadiusRatio ?? 0) / radius),
    // Frame the Breakwater benchmark at 91% of the image height.
    fov: wet ? 29.444768 : 35,
    offsetX: 0,
    offsetY: 0,
    etSec: config.etSec,
    layer: config.layer,
    display: config.display,
    phase: preset === 'full' ? 0 : preset === 'grazing' ? 105 : config.phase,
  }
  let state = initial
  const circulation = document.querySelector<HTMLSelectElement>('#circulation')!
  if (venus) {
    circulation.parentElement!.hidden = false
    circulation.onchange = () => setView({ circulation: circulation.value as View['circulation'] })
  }

  function draw() {
    const body = compare.checked ? reference : current
    if (updating || !body) return
    if (displayed !== body) {
      if (displayed) scene.remove(displayed.mesh)
      scene.add(body.mesh)
      displayed = body
    }
    const calibrated = state.display !== 'shipped'
    if (body.setWetDisplay) {
      const mode = state.layer === 'all' ? 0 : wetLayers[state.layer as keyof typeof wetLayers][1]
      body.setWetDisplay(mode, calibrated, state.display === 'neutral')
    } else if (body.setGiantDisplay) body.setGiantDisplay(state.layer as GiantLayer, calibrated)
    else for (const child of body.mesh.children) child.visible = state.layer === 'all'
    const up = new THREE.Vector3(0, 1, 0).applyQuaternion(camera.quaternion)
    const direction =
      state.sunLongitude === undefined
        ? camera.position.clone().normalize().applyAxisAngle(up, THREE.MathUtils.degToRad(state.phase))
        : polar(state.sunLongitude, state.sunLatitude ?? 0)
    light.position.copy(direction).multiplyScalar(1e6)
    body.setVenusFlow?.(state.circulation ?? 'shear')
    body.update?.({
      sunDirWorld: direction,
      sunDistanceKm: state.sunDistanceKm,
      etSec: state.etSec,
      sunLightIntensity: light.intensity,
    })
    const angle =
      state.sunLongitude === undefined ? state.phase : THREE.MathUtils.radToDeg(camera.position.angleTo(direction))
    phase.value = String(angle)
    document.querySelector('#degrees')!.textContent = angle.toFixed(1) + '°'
    renderer.setRenderTarget(null)
    renderer.clear()
    if (calibrated && !radiance) renderer.render(scene, camera)
    else {
      post ??= createStarPostprocessing(renderer, scene, camera, {
        mode: defaults.sunPostprocessMode,
        exposure: defaults.sunExposure,
        toneMap: defaults.sunToneMap,
        bloom: {
          threshold: defaults.sunBloomThreshold,
          strength: defaults.sunBloomStrength,
          radius: defaults.sunBloomRadius,
          resolutionScale: defaults.sunBloomResolutionScale,
        },
      })
      if (radiance)
        post?.update({
          exposure: calibrated ? 1 : defaults.sunExposure,
          toneMap: calibrated ? 'none' : defaults.sunToneMap,
          bloom: { strength: calibrated ? 0 : defaults.sunBloomStrength },
        })
      post?.render()
    }
  }

  function project() {
    const { clientWidth: width, clientHeight: height } = canvas
    camera.aspect = width / height
    if (state.offsetX || state.offsetY) camera.setViewOffset(width, height, state.offsetX, state.offsetY, width, height)
    else camera.clearViewOffset()
  }

  function setView(changes: Partial<View>) {
    const next = { ...state, ...changes }
    if ('phase' in changes && !('sunLongitude' in changes)) {
      next.sunLongitude = next.sunLatitude = undefined
    }
    if (!Array.from(layer.options).some((option) => option.value === next.layer))
      throw new Error('Layer unavailable for this body: ' + next.layer)
    if (!Array.from(display.options).some((option) => option.value === next.display))
      throw new Error('Display unavailable for this body: ' + next.display)
    if (
      Object.values(next).some((value) => typeof value === 'number' && !Number.isFinite(value)) ||
      Math.abs(next.latitude) > 90 ||
      Math.abs(next.sunLatitude ?? 0) > 90 ||
      Math.abs(next.phase) > 180 ||
      (next.sunDistanceKm !== undefined && next.sunDistanceKm <= 695700) ||
      next.distance < 1.001 ||
      next.distance > 400 ||
      next.fov <= 0 ||
      next.fov >= 180 ||
      (next.sunLatitude !== undefined && next.sunLongitude === undefined)
    )
      throw new Error('Invalid preview geometry')
    state = next
    layer.value = next.layer
    display.value = next.display
    circulation.value = next.circulation ?? 'shear'
    time.value = String(next.etSec)
    camera.fov = next.fov
    camera.position.copy(polar(next.longitude, next.latitude)).multiplyScalar(next.distance * radius)
    project()
    updating = true
    orbit.update()
    if (state.roll) camera.rotateZ(-THREE.MathUtils.degToRad(state.roll))
    updating = false
    draw()
    return {
      ...state,
      position: camera.position.toArray(),
      light: light.position.clone().normalize().toArray(),
      radius,
      revision: displayed && revisions.get(displayed),
      width: canvas.width,
      height: canvas.height,
      maxTextureSize: renderer.capabilities.maxTextureSize,
    }
  }
  orbit.addEventListener('change', () => {
    if (updating) return
    const { x, y, z } = camera.position
    state = {
      ...state,
      longitude: THREE.MathUtils.radToDeg(Math.atan2(y, x)),
      latitude: THREE.MathUtils.radToDeg(Math.atan2(z, Math.hypot(x, y))),
      distance: camera.position.length() / radius,
    }
    draw()
  })
  const resize = new ResizeObserver(() => {
    const { clientWidth: width, clientHeight: height } = canvas
    if (!width || !height) return
    renderer.setSize(width, height, false)
    post?.resize(width, height)
    project()
    draw()
  })
  resize.observe(canvas)
  renderer.setSize(canvas.clientWidth, canvas.clientHeight, false)
  phase.oninput = () => setView({ phase: phase.valueAsNumber })
  time.onchange = () => setView({ etSec: time.valueAsNumber || 0 })
  display.onchange = () => setView({ display: display.value as View['display'] })
  layer.onchange = () => setView({ layer: layer.value as View['layer'] })
  compare.onchange = draw
  document.querySelector('#reset')!.addEventListener('click', () => setView(initial))
  freeze.onclick = () => {
    const old = reference
    reference = old ? undefined : current
    compare.checked = false
    compare.disabled = !reference
    freeze.textContent = reference ? 'Release reference' : 'Freeze reference'
    draw()
    if (old && old !== current) old.dispose()
  }
  setView(initial)
  // Measure linear radiance before display compression or the sky. A separate
  // half-float target keeps values above unity in the forward-scattering lobe.
  function measureVenus() {
    if (!venus || state.display !== 'calibrated' || !displayed) throw new Error('Select calibrated Venus first')
    const width = canvas.width,
      height = canvas.height
    const buffer = new THREE.WebGLRenderTarget(width, height, { type: THREE.HalfFloatType })
    const original = renderer.getRenderTarget()
    const rgba = new Uint16Array(width * height * 4)
    try {
      renderer.setRenderTarget(buffer)
      renderer.clear()
      renderer.render(scene, camera)
      renderer.readRenderTargetPixels(buffer, 0, 0, width, height, rgba)
    } finally {
      renderer.setRenderTarget(original)
      buffer.dispose()
    }
    const flux = [0, 0, 0]
    const row: number[] = []
    let maxGreen = 0
    for (let i = 0; i < rgba.length; i += 4) {
      const g = THREE.DataUtils.fromHalfFloat(rgba[i + 1])
      flux[0] += THREE.DataUtils.fromHalfFloat(rgba[i])
      flux[1] += g
      flux[2] += THREE.DataUtils.fromHalfFloat(rgba[i + 2])
      maxGreen = Math.max(maxGreen, g)
      if (Math.floor(i / (width * 4)) === Math.floor(height / 2)) row.push(g)
    }
    return { flux, maxGreen, row }
  }
  Object.assign(window, { planetPreview: { setView, ...(venus ? { measureVenus } : {}) } })

  let latest = 0
  async function reload(revision: number) {
    latest = revision
    document.body.dataset.state = 'loading'
    const level =
      ringedClouds && config.level === 'full' && renderer.capabilities.maxTextureSize < 8192 ? 'medium' : config.level
    const pair = config.files.optics
      ? {
          color: '/maps/albedo?v=' + revision,
          optics: '/maps/optics?v=' + revision,
          beam: config.files.beam ? '/maps/beam?v=' + revision : giantClouds?.maps[level]?.beam,
          wake: config.files.wake ? '/maps/wake?v=' + revision : undefined,
        }
      : (venus?.[level] ?? giantClouds?.maps[level])
    const weather = uranusWeather?.[level]
    const next = createBodyMesh({
      bodyId,
      appearance: weather
        ? { ...appearance, uranusWeather: { preview: weather } }
        : venus && pair
          ? { ...appearance, venus: { preview: pair } }
          : pair
            ? {
                ...appearance,
                surface: { ...appearance.surface, highDetail: true },
                giantClouds: {
                  ...giantClouds,
                  maps: { preview: pair },
                  colorScale: config.colorScale ?? giantClouds?.colorScale ?? 1.2,
                },
              }
            : appearance,
    })
    try {
      await Promise.all([next.ready, next.detail?.ready])
      if (revision !== latest) return
      if (wet && next.detail?.level() !== 'full') throw new Error('Failed to load the global surface and cloud maps')
      if (wet && !next.getWetSurveyLoaded?.()) throw new Error('Failed to load the maps of the strait')
      if (!giant && appearance.surface.texture?.url && !next.mesh.material.map)
        throw new Error('Failed to load body texture')
      revisions.set(next, revision)
      const old = current
      current = next
      draw()
      if (old && old !== reference) old.dispose()
      freeze.disabled = false
      status.textContent = 'Updated ' + new Date().toLocaleTimeString()
      error.textContent = ''
      document.body.dataset.state = 'ready'
      document.body.dataset.revision = String(revision)
    } catch (reason) {
      if (revision !== latest) return
      fail(String(reason) + (current ? '. Keeping previous bake.' : ''))
    } finally {
      if (current !== next) next.dispose()
    }
  }

  import.meta.hot?.on('planet:reload', reload)
  void reload(0)
  window.addEventListener('pagehide', (event) => {
    if (event.persisted) return
    latest++
    resize.disconnect()
    orbit.dispose()
    current?.dispose()
    if (reference && reference !== current) reference.dispose()
    post?.dispose()
    renderer.dispose()
  })
}

try {
  start(await (await fetch('/maps/config')).json())
} catch (reason) {
  fail(reason)
}
