import * as THREE from 'three'
import { expect, it, vi } from 'vitest'

import { createBodyMesh } from './BodyMesh.js'

it('keeps the stock and high detail cache keys isolated, while sharing within each mode', async () => {
  vi.stubGlobal('window', { location: { href: 'http://127.0.0.1/' } })
  const loader = vi.spyOn(THREE.TextureLoader.prototype, 'loadAsync').mockImplementation(async (url) => {
    const tex = new THREE.Texture()
    tex.image = { width: 2048, height: url.endsWith('square.png') ? 2048 : 1024 }
    return tex
  })
  const make = (highDetail?: boolean, url = 'basalt.jpg') =>
    createBodyMesh({
      appearance: {
        surface: {
          color: '#ffffff',
          highDetail,
          texture: { url },
          normalTexture: { url: 'normal.jpg' },
          roughnessTexture: { url: 'roughness.png' },
        },
      },
    })
  const stock = make()
  const enhanced = make(true)
  const extra = make(true)
  const square = make(true, 'square.png')
  const ordinary = make(false)
  const all = [stock, enhanced, extra, square, ordinary]
  try {
    await Promise.all(all.map((b) => b.ready))
    expect(loader).toHaveBeenCalledTimes(7)
    expect(ordinary.mesh.geometry.parameters.widthSegments).toEqual(48)
    expect(enhanced.mesh.geometry.parameters.widthSegments).toEqual(96)
    const squareMap = square.mesh.material.map!
    expect(squareMap.wrapT).toBe(THREE.RepeatWrapping)
    expect(squareMap.anisotropy).toBe(1)
    for (const key of ['map', 'normalMap', 'roughnessMap'] as const) {
      const normal = stock.mesh.material[key]!
      const hires = enhanced.mesh.material[key]!
      expect(normal).toBe(ordinary.mesh.material[key])
      expect(hires).toBe(extra.mesh.material[key])
      expect(normal).not.toBe(hires)
      expect(normal.wrapT).toBe(THREE.RepeatWrapping)
      expect(normal.anisotropy).toEqual(1)
      expect(hires.wrapS).toBe(THREE.RepeatWrapping)
      expect(hires.wrapT).toBe(THREE.ClampToEdgeWrapping)
      expect(hires.anisotropy).toEqual(16)
    }
    const release = vi.spyOn(enhanced.mesh.material.map!, 'dispose')
    enhanced.dispose()
    expect(release).toHaveBeenCalledTimes(0)
    extra.dispose()
    expect(release).toHaveBeenCalledTimes(1)
  } finally {
    for (const body of all) body.dispose()
    loader.mockRestore()
    vi.unstubAllGlobals()
  }
})
