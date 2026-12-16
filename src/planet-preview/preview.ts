import * as THREE from 'three'
import { OrbitControls } from 'three/examples/jsm/controls/OrbitControls.js'
import { createBodyMesh } from '../scene/BodyMesh.js'
import { SOL_SCENE } from '../scenes/sol.js'

type Config = {
  phase: number
  normalScale: number
  roughness: number
  files: Record<string, string>
}
type Body = ReturnType<typeof createBodyMesh>

const config: Config = await (await fetch('/maps/config')).json()
const view = new URLSearchParams(location.search).get('view')
document.body.classList.toggle('capture', !!view)
const phase = document.querySelector<HTMLInputElement>('#phase')!
const relief = document.querySelector<HTMLInputElement>('#relief')!
const freeze = document.querySelector<HTMLButtonElement>('#freeze')!
const compare = document.querySelector<HTMLInputElement>('#compare')!
const status = document.querySelector('#status')!
const error = document.querySelector('#error')!
const warning = document.querySelector('#warning')!
for (const [key, file] of Object.entries(config.files)) {
  const label = document.createElement('dt')
  label.textContent = key
  const name = document.createElement('dd')
  name.textContent = file
  document.querySelector('dl')!.append(label, name)
}
relief.checked = !!config.files.normal
relief.disabled = !relief.checked

const canvas = document.querySelector('canvas')!
function createRenderer() {
  try {
    return new THREE.WebGLRenderer({ canvas, antialias: true })
  } catch (reason) {
    status.textContent = 'Preview unavailable'
    error.textContent = 'Could not start WebGL. Check browser graphics support.'
    document.body.dataset.state = 'error'
    throw reason
  }
}
const renderer = createRenderer()
renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2))
const scene = new THREE.Scene()
scene.background = new THREE.Color('#05070a')
const camera = new THREE.PerspectiveCamera(35, 1, 0.005, 200)
camera.up.set(0, 0, 1)
camera.position.set(0, -4.3, 0)
const orbit = new OrbitControls(camera, canvas)
orbit.enablePan = false
orbit.minDistance = 1.02
orbit.maxDistance = 25
const { primaryLight, viewer } = SOL_SCENE
const light = new THREE.PointLight(primaryLight.color, primaryLight.intensity, 0, 0)
scene.add(light, new THREE.AmbientLight(0xffffff, viewer.ambientLightIntensity))

let current: Body | undefined
let reference: Body | undefined
let displayed: Body | undefined

function draw() {
  const body = compare.checked ? reference : current
  if (displayed !== body) {
    if (displayed) scene.remove(displayed.mesh)
    if (body) scene.add(body.mesh)
    displayed = body
  }
  body?.mesh.material.normalScale.setScalar(relief.checked ? config.normalScale : 0)
  // Rotate around the camera's up axis so phase stays fixed while orbiting.
  const angle = Number(phase.value)
  document.querySelector('#degrees')!.textContent = Math.round(angle) + '°'
  const up = new THREE.Vector3(0, 1, 0).applyQuaternion(camera.quaternion)
  light.position
    .copy(camera.position)
    .normalize()
    .applyAxisAngle(up, THREE.MathUtils.degToRad(angle))
    .multiplyScalar(1000)
  renderer.render(scene, camera)
}

function resize() {
  const { clientWidth: width, clientHeight: height } = canvas
  if (!width || !height) return
  renderer.setSize(width, height, false)
  camera.aspect = width / height
  camera.zoom = Math.min(1, camera.aspect)
  camera.updateProjectionMatrix()
  draw()
}
function reset() {
  phase.value = String(view === 'full' ? 0 : view === 'grazing' ? 105 : config.phase)
  camera.position.set(0, view === 'far' ? 4.3 : view === 'detail' ? -1.6 : -4.3, 0)
  orbit.update()
  draw()
}
orbit.addEventListener('change', draw)
new ResizeObserver(resize).observe(canvas)
phase.oninput = relief.onchange = compare.onchange = draw
document.querySelector('button#reset')!.addEventListener('click', reset)
freeze.onclick = () => {
  const old = reference
  reference = old ? undefined : current
  compare.checked = false
  compare.disabled = !reference
  freeze.textContent = reference ? 'Release reference' : 'Freeze reference'
  draw()
  if (old && old !== current) old.dispose()
}
reset()
resize()

function checkMaps(body: Body) {
  const { map, normalMap, roughnessMap } = body.mesh.material
  const maps: Record<string, THREE.Texture | null> = { albedo: map, normal: normalMap, 'roughness-map': roughnessMap }
  const warnings = []
  for (const [key, file] of Object.entries(config.files)) {
    const image = maps[key]?.image as HTMLImageElement | undefined
    if (!image) throw new Error('Unable to load ' + file)
    if (image.width !== 2 * image.height) warnings.push(file + ' is not 2:1.')
    if (map && (image.width !== map.image.width || image.height !== map.image.height))
      warnings.push(file + ' differs in size from albedo.')
  }
  return warnings.join(' ')
}

let latest = 0
async function reload(revision: number) {
  latest = revision
  document.body.dataset.state = 'loading'
  const texture = (key: string) => (config.files[key] ? { url: '/maps/' + key + '?v=' + revision } : undefined)
  const next = createBodyMesh({
    bodyId: 'PREVIEW',
    appearance: {
      surface: {
        color: '#ffffff',
        texture: texture('albedo'),
        normalTexture: texture('normal'),
        roughnessTexture: texture('roughness-map'),
        normalScale: config.normalScale,
        roughness: config.roughness,
      },
    },
  })
  try {
    await next.ready
    if (revision !== latest) return
    warning.textContent = checkMaps(next)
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
    error.textContent = String(reason) + (current ? '. Keeping previous bake.' : '')
    if (!current) status.textContent = 'Waiting for a valid bake'
    document.body.dataset.state = 'error'
  } finally {
    if (next !== current) next.dispose()
  }
}

import.meta.hot?.on('planet:reload', reload)
void reload(0)
