import { readFileSync } from 'node:fs'
import { createRequire } from 'node:module'

import * as THREE from 'three'
import { afterEach, expect, it, vi } from 'vitest'

import { SOL_SCENE } from '../scenes/sol.js'
import * as cache from './loadTextureCached.js'
import { createRingMesh } from './RingMesh.js'

const { PNG } = createRequire(import.meta.url)('pngjs')
const bodies = SOL_SCENE.bodies.filter((body) => body.style.appearance.rings)
afterEach(() => vi.restoreAllMocks())

it.each(bodies)('samples the $id profile radially on both faces with no seam or opacity floor', async (body) => {
  const { innerRadiusRatio: innerRadius, outerRadiusRatio: outerRadius, textureUrl } = body.style.appearance.rings!
  const texture = new THREE.Texture()
  const release = vi.fn()
  const load = vi.spyOn(cache, 'loadTextureCached').mockResolvedValue({ texture, release })
  const { mesh, ready, dispose } = createRingMesh({ innerRadius, outerRadius, textureUrl })
  expect(mesh.material.visible).toBe(false)
  await ready
  expect(load).toHaveBeenCalledWith(textureUrl, { colorSpace: THREE.NoColorSpace })
  expect(mesh.material.visible).toBe(true)
  expect(mesh.material.alphaMap).toBe(texture)
  expect(mesh.material.side).toBe(THREE.DoubleSide)
  expect(mesh.material.alphaTest).toBe(0)
  expect(texture.generateMipmaps).toBe(true)
  expect(texture.minFilter).toBe(THREE.LinearMipmapLinearFilter)

  const { position, uv } = mesh.geometry.attributes
  let worstKm = 0
  for (let i = 0; i < position.count; i++) {
    const r = Math.hypot(position.getX(i), position.getY(i))
    const sample = innerRadius + uv.getX(i) * (outerRadius - innerRadius)
    worstKm = Math.max(worstKm, body.style.radiusKm * Math.abs(r - sample))
    expect(uv.getY(i)).toBe(0.5)
  }
  expect(worstKm).toBeLessThan(0.02)
  dispose()
  dispose()
  expect(release).toHaveBeenCalledOnce()
  expect(mesh.material.alphaMap).toBeNull()
})

it('releases a late texture without displaying it', async () => {
  const release = vi.fn()
  vi.spyOn(cache, 'loadTextureCached').mockResolvedValue({ texture: new THREE.Texture(), release })
  const ring = createRingMesh({ innerRadius: 1, outerRadius: 2, textureUrl: 'test' })
  ring.dispose()
  await ring.ready
  expect(release).toHaveBeenCalledOnce()
  expect(ring.mesh.material.visible).toBe(false)
})

function profile(id: string, start: number, end: number) {
  const { appearance, radiusKm } = bodies.find((b) => b.id === id)!.style
  const rings = appearance.rings!
  expect(radiusKm * rings.innerRadiusRatio).toBeCloseTo(start, 6)
  expect(radiusKm * rings.outerRadiusRatio).toBeCloseTo(end, 6)
  const { width, height, data } = PNG.sync.read(readFileSync('public/' + rings.textureUrl))
  expect([width, height]).toEqual([4096, 1])
  return (lo: number, hi: number) => {
    let sum = 0
    let count = 0
    for (let i = 0; i < width; i++) {
      const r = start + ((end - start) * (i + 0.5)) / width
      if (lo <= r && r < hi) {
        sum += data[4 * i + 1] / 255
        count++
      }
    }
    return sum / count
  }
}

it('places B between C and the Cassini Division and resolves the Encke gap in A', () => {
  const blocked = profile('SATURN', 74491, 136770)
  expect(blocked(74491, 91975)).toBeCloseTo(0.097, 2)
  expect(blocked(91975, 117570)).toBeCloseTo(0.883, 2)
  expect(blocked(117570, 122050)).toBeCloseTo(0.109, 2)
  expect(blocked(122050, 136770)).toBeCloseTo(0.509, 2)
  expect(blocked(133423, 133745)).toBeLessThan(0.015)
  expect(blocked(133000, 133400)).toBeGreaterThan(0.3)
  expect(blocked(133800, 134200)).toBeGreaterThan(0.3)
})

it('retains the historical C22b Uranus profile for comparisons with the coverage-only material', () => {
  const blocked = profile('URANUS', 41500, 51500)
  // Six is only 1.53 km wide, narrower than one texel.
  expect(blocked(41836, 41840)).toBeGreaterThan(0)
  expect(blocked(45000, 45500)).toBe(0)
  expect(blocked(51130, 51160)).toBeCloseTo(1 - Math.exp(-1.4), 2)
  expect(blocked(41500, 51500)).toBeCloseTo(0.0054, 4)
})
