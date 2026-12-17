import * as THREE from 'three'

import type { Guide } from '../atlas/draw.js'
import {
  formatKm,
  guideInterval,
  KM_PER_UNIT,
  lightTime,
  LIGHT_KM_S,
  LIGHT_LANDMARKS,
} from '../controls/physicalScale.js'
import { interval } from '../utils/interval.js'

const lightSecond = LIGHT_KM_S / KM_PER_UNIT
const steps = 14

// Unit geometry stays fixed. Only the scale changes as the camera moves.
function lines(mode: 'rings' | 'grid' | 'landmark') {
  const points: number[] = []
  const segment = (x: number, y: number, u: number, v: number) => points.push(x, y, 0, u, v, 0)
  if (mode === 'grid') {
    for (let i = -steps; i <= steps; i++) {
      segment(i, -steps, i, steps)
      segment(-steps, i, steps, i)
    }
  } else {
    const count = mode === 'rings' ? steps : 1
    for (let i = 1; i <= count; i++) {
      const delta = Math.PI / 128
      for (let j = 0; j < 256; j++) {
        const a = j * delta
        segment(i * Math.cos(a), i * Math.sin(a), i * Math.cos(a + delta), i * Math.sin(a + delta))
      }
    }
  }
  const geometry = new THREE.BufferGeometry()
  geometry.setAttribute('position', new THREE.Float32BufferAttribute(points, 3))
  const material = new THREE.LineDashedMaterial({
    color: '#91ffb0',
    transparent: true,
    depthWrite: false,
    dashSize: 4,
    gapSize: 5,
  })
  return new THREE.LineSegments(geometry, material).computeLineDistances()
}

function element(parent: HTMLElement, className: string) {
  const el = document.createElement('div')
  el.className = className
  parent.append(el)
  return el
}

/** A focus-plane ruler and independent, star-centered guides in the orbital plane. */
export function createDistanceGuides(
  container: HTMLElement,
  scene: THREE.Scene,
  north: THREE.Vector3,
  planets: THREE.Mesh[],
) {
  const root = element(container, 'distanceGuides')
  const bar = element(root, 'distanceScale')
  const ruler = element(bar, 'distanceRuler')
  const caption = element(bar, 'distanceCaption')
  const details = element(bar, 'distanceDetails')
  const plane = new THREE.Group()
  plane.quaternion.setFromUnitVectors(new THREE.Vector3(0, 0, 1), north)
  const modes = { rings: lines('rings'), grid: lines('grid') }
  const landmarks = LIGHT_LANDMARKS.map((seconds) => {
    const ring = lines('landmark')
    ring.scale.setScalar(seconds * lightSecond)
    const label = element(root, 'distanceLandmark')
    element(label, 'distanceRadius').textContent = lightTime(seconds)
    const count = element(label, 'distanceCount')
    plane.add(ring)
    return { ring, label, seconds, count }
  })
  plane.add(modes.rings, modes.grid)
  // Keep subpixel planet locations legible without changing meshes or hit targets.
  const positions = new THREE.Float32BufferAttribute(new Float32Array(planets.length * 3), 3)
  const markers = new THREE.Points(
    new THREE.BufferGeometry().setAttribute('position', positions),
    new THREE.PointsMaterial({ color: '#ecfff4', size: 4, sizeAttenuation: false, depthWrite: false }),
  )
  markers.frustumCulled = false
  scene.add(plane, markers)

  const offset = new THREE.Vector3()
  const depth = new THREE.Vector3()
  const anchor = new THREE.Vector3()
  const point = new THREE.Vector3()

  function update(
    camera: THREE.PerspectiveCamera,
    target: THREE.Vector3,
    star: THREE.Vector3,
    mode: Guide,
    showBar: boolean,
    enlarged: boolean,
  ) {
    const h = container.clientHeight,
      w = container.clientWidth
    camera.updateMatrixWorld()
    const projection = (2 * Math.tan(THREE.MathUtils.degToRad(camera.fov / 2))) / h
    const atFocus = -depth.copy(target).applyMatrix4(camera.matrixWorldInverse).z
    const atStar = -depth.copy(star).applyMatrix4(camera.matrixWorldInverse).z
    const inclination = Math.abs(offset.subVectors(camera.position, star).normalize().dot(north))
    const fade = THREE.MathUtils.smoothstep(inclination, 0.03, 0.22)
    plane.visible = mode !== 'off' && atStar > camera.near && fade > 0 && h > 0
    markers.visible = plane.visible
    let spacing = ''
    if (mode !== 'off' && plane.visible) {
      plane.position.copy(star)
      const perPx = projection * atStar
      const seconds = guideInterval((150 * perPx) / lightSecond)
      const step = seconds * lightSecond
      modes.grid.visible = mode === 'grid'
      modes.rings.visible = mode === 'rings'
      const guide = modes[mode]
      guide.scale.setScalar(step)
      guide.material.scale = step / perPx
      guide.material.opacity = 0.3 * fade
      spacing = (mode === 'rings' ? 'Rings' : 'Grid') + ' every ' + lightTime(seconds)

      let visible = 0
      for (const planet of planets) {
        const distance = -depth.copy(planet.position).applyMatrix4(camera.matrixWorldInverse).z
        if (distance > camera.near && planet.scale.x * 2 < distance * projection * 3) {
          const { x, y, z } = planet.position
          positions.setXYZ(visible++, x, y, z)
        }
      }
      positions.needsUpdate = true
      markers.geometry.setDrawRange(0, visible)

      // Anchor each caption on its world-space circle and project with the scene camera.
      anchor.setFromMatrixColumn(camera.matrixWorld, 0).projectOnPlane(north).normalize()
      anchor.applyAxisAngle(north, w < h ? Math.PI / 2 : Math.PI / 3)
      for (const { ring, label, seconds, count } of landmarks) {
        const radius = seconds * lightSecond
        const pixels = radius / perPx
        ring.visible = pixels > 52 && pixels < Math.max(w, h)
        ring.material.scale = pixels
        ring.material.opacity = 0.8 * fade
        point.copy(star).addScaledVector(anchor, radius).project(camera)
        const x = ((point.x + 1) * w) / 2
        const y = ((1 - point.y) * h) / 2
        label.hidden =
          !ring.visible || fade < 0.5 || Math.abs(point.z) > 1 || x < 62 || x > w - 62 || y < 22 || y > h - 22
        if (!label.hidden) {
          const within = planets.reduce((n, mesh) => n + Number(mesh.position.distanceTo(star) <= radius), 0)
          const text = within + ' of ' + planets.length + ' planets'
          if (count.textContent !== text) count.textContent = text
          label.style.transform = 'translate(' + x + 'px,' + y + 'px) translate(-50%,-50%)'
        }
      }
    } else {
      for (const { label } of landmarks) if (!label.hidden) label.hidden = true
      if (mode !== 'off') spacing = 'Choose Scale → Fit system to see guides'
    }

    const hidden = !showBar || atFocus <= 0 || h === 0
    if (bar.hidden !== hidden) bar.hidden = hidden
    if (bar.hidden) return
    const kmPerPixel = atFocus * projection * KM_PER_UNIT
    const km = interval(140 * kmPerPixel)
    const text = formatKm(km) + ' · ' + lightTime(km / LIGHT_KM_S)
    const note = [enlarged ? 'Bodies enlarged' : '', spacing].filter(Boolean).join(' · ')
    const width = Number((km / kmPerPixel).toFixed(2)) + 'px'
    if (caption.textContent !== text) caption.textContent = text
    if (details.textContent !== note) details.textContent = note
    if (ruler.style.width !== width) ruler.style.width = width
  }

  function dispose() {
    root.remove()
    scene.remove(plane, markers)
    markers.material.dispose()
    markers.geometry.dispose()
    for (const line of [modes.grid, modes.rings, ...landmarks.map((item) => item.ring)]) {
      line.geometry.dispose()
      line.material.dispose()
    }
  }

  return { update, dispose }
}
