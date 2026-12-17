import * as THREE from 'three'

const markerDiameter = 6

/** Visible positions and the larger hit areas share the same projection and occlusion test. */
export function createPlanetMarkers(root: HTMLElement, planets: THREE.Mesh[]) {
  const markers = planets.map((mesh) => {
    const dot = document.createElement('div')
    dot.className = 'planetMarker'
    dot.dataset.bodyId = mesh.userData.bodyId
    dot.hidden = true
    root.append(dot)
    return { mesh, dot, x: 0, y: 0, pickable: false }
  })
  const projected = new THREE.Vector3()
  const ray = new THREE.Ray()
  const sphere = new THREE.Sphere()
  const surface = new THREE.Vector3()

  function obscures(other: THREE.Mesh, distance: number) {
    sphere.set(other.position, other.scale.x)
    return ray.intersectSphere(sphere, surface) !== null && ray.origin.distanceTo(surface) < distance
  }

  function update(
    camera: THREE.PerspectiveCamera,
    star: THREE.Mesh,
    enabled: boolean,
    perPixel: number,
    w: number,
    h: number,
  ) {
    for (const marker of markers) {
      const { mesh, dot } = marker
      marker.pickable = false
      const depth = -projected.copy(mesh.position).applyMatrix4(camera.matrixWorldInverse).z
      const pixels = (2 * mesh.scale.x) / (depth * perPixel)
      if (enabled && mesh.visible && depth > camera.near && depth < camera.far && pixels < 24) {
        projected.copy(mesh.position).project(camera)
        if (Math.abs(projected.x) <= 1 && Math.abs(projected.y) <= 1) {
          ray.origin.copy(camera.position)
          ray.direction.subVectors(mesh.position, camera.position).normalize()
          const distance = camera.position.distanceTo(mesh.position)
          if (!obscures(star, distance) && !planets.some((body) => body !== mesh && obscures(body, distance))) {
            marker.x = ((1 + projected.x) * w) / 2
            marker.y = ((1 - projected.y) * h) / 2
            marker.pickable = true
          }
        }
      }
      const hidden = !marker.pickable || pixels >= 2 * markerDiameter
      if (dot.hidden !== hidden) dot.hidden = hidden
      if (!hidden) {
        // Fade the marker as surface detail becomes visible. Keep its pick area.
        dot.style.opacity = String(1 - THREE.MathUtils.smoothstep(pixels, markerDiameter, 2 * markerDiameter))
        dot.style.transform = `translate(${marker.x}px, ${marker.y}px) translate(-50%, -50%)`
      }
    }
  }

  function pickMarker(x: number, y: number, touch: boolean) {
    let min = touch ? 22 : 12
    let nearest: THREE.Mesh | undefined
    for (const marker of markers) {
      if (!marker.pickable) continue
      const distance = Math.hypot(x - marker.x, y - marker.y)
      if (distance < min) {
        min = distance
        nearest = marker.mesh
      }
    }
    return nearest
  }
  return { update, pickMarker }
}
