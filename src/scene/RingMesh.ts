import * as THREE from 'three'

import { isTextureCacheClearedError, loadTextureCached } from './loadTextureCached.js'

export type CreateRingMeshOptions = {
  /** Inner and outer edges in units of the parent's mean radius. */
  innerRadius: number
  outerRadius: number
  segments?: number
  /** Linear coverage strip from inner to outer edge, independent of tint. */
  textureUrl?: string
  color?: THREE.ColorRepresentation
}

/** Sample a thin equatorial annulus with independent tint and radial coverage. */
export function createRingMesh(options: CreateRingMeshOptions) {
  // At Saturn's A ring, 1024 sides put the maximum chord error below 0.65 km.
  const geometry = new THREE.RingGeometry(options.innerRadius, options.outerRadius, options.segments ?? 1024)
  const { position, uv } = geometry.attributes
  const span = options.outerRadius - options.innerRadius
  for (let i = 0; i < position.count; i++) {
    const radius = Math.hypot(position.getX(i), position.getY(i))
    const u = (radius - options.innerRadius) / span
    // One row. No angle or seam, so the GPU's mip footprint only sees radial change.
    uv.setXY(i, THREE.MathUtils.clamp(u, 0, 1), 0.5)
  }

  const material = new THREE.MeshStandardMaterial({
    color: options.color ?? '#ffffff',
    transparent: true,
    side: THREE.DoubleSide,
    depthWrite: false,
    roughness: 0.95,
    metalness: 0,
    // Avoid flashing a solid annulus before the profile arrives or on a failed request.
    visible: !options.textureUrl,
  })
  const mesh = new THREE.Mesh(geometry, material)
  let disposed = false
  let releaseMap: (() => void) | undefined
  const ready = options.textureUrl
    ? loadTextureCached(options.textureUrl, { colorSpace: THREE.NoColorSpace })
        .then(({ texture, release }) => {
          if (disposed) {
            release()
            return
          }
          // Linear green stores 1 - transmission. Each generated mip averages
          // the blocked fraction, so unresolved rings fade with projected width.
          texture.wrapS = texture.wrapT = THREE.ClampToEdgeWrapping
          texture.generateMipmaps = true
          texture.minFilter = THREE.LinearMipmapLinearFilter
          texture.magFilter = THREE.LinearFilter
          releaseMap = release
          material.alphaMap = texture
          material.visible = true
          material.needsUpdate = true
        })
        .catch((err) => {
          if (disposed || isTextureCacheClearedError(err)) return
          console.warn('Failed to load ring coverage', options.textureUrl, err)
        })
    : Promise.resolve()

  return {
    mesh,
    ready,
    dispose: () => {
      if (disposed) return
      disposed = true
      material.alphaMap = null
      releaseMap?.()
      geometry.dispose()
      material.dispose()
    },
  }
}
