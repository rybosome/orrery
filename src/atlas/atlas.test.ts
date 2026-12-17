import { readFileSync } from 'node:fs'
import { gunzipSync } from 'node:zlib'
import { Object3D, PerspectiveCamera } from 'three'
import { describe, expect, it } from 'vitest'
import { projectDestination, sun, trappist, separation } from './systems'
import { centerDistance, galaxy, nearby, overview, pan, step, wheelZoom, zoom } from './view'

describe('sky directions', () => {
  it.each([sun, trappist])('projects $name at infinity and honors the foreground bodies', (system) => {
    const camera = new PerspectiveCamera(50, 1, 0.001, 10)
    camera.position.set(32, 19, 73)
    camera.lookAt(camera.position.clone().add(system.direction))
    camera.updateMatrixWorld()
    const p = projectDestination(system, camera, [])
    expect(p?.x).toBeCloseTo(0.5)
    expect(p?.y).toBeCloseTo(0.5)
    const body = new Object3D()
    body.position.copy(camera.position).addScaledVector(system.direction, 6)
    expect(projectDestination(system, camera, [body])).toBeNull()
    body.position.addScaledVector(system.direction, -12)
    expect(projectDestination(system, camera, [body])).toEqual(p)
    camera.lookAt(body.position)
    camera.updateMatrixWorld()
    expect(projectDestination(system, camera, [])).toBeNull()
  })

  it('distinguishes the Galactic projection from the 3D separation', () => {
    expect(Math.hypot(trappist.x, trappist.y)).toBeCloseTo(22.27)
    expect(separation).toBe(40.5)
    expect(sun.direction.toArray()).toEqual([0, 0, 1])
  })
})

describe('atlas motion', () => {
  it('can traverse both ways through every intermediate scale on the same path', () => {
    let v = overview()
    for (let i = 0; i < 17; i++) {
      const next = zoom(v, step)!
      expect(next.span).toBeGreaterThan(v.span)
      expect(next.x).toBeCloseTo(overview(next.span).x)
      expect(next.y).toBeCloseTo(overview(next.span).y)
      v = next
    }
    expect(v).toEqual({ x: 0, y: -centerDistance, span: galaxy })
    while (v.span > nearby) {
      v = zoom(v, -step)!
      expect(v.x).toBeCloseTo(overview(v.span).x)
      expect(v.y).toBeCloseTo(overview(v.span).y)
    }
    expect(zoom(v, -50)?.span).toBe(4)
  })

  it('keeps a star under the pointer when zooming in for a closer look', () => {
    const v = overview()
    const offset = { x: (trappist.x - v.x) / v.span, y: (trappist.y - v.y) / v.span }
    const next = zoom(v, -step, offset)!
    expect((trappist.x - next.x) / next.span).toBeCloseTo(offset.x)
    expect((trappist.y - next.y) / next.span).toBeCloseTo(offset.y)
  })

  it('bounds panning and stops short of imaginary local detail in a distant arm', () => {
    const v = pan(overview(20000), 1e7, 0)
    expect(v.x).toBeLessThan(40000)
    expect(zoom(v, -step)).toBeNull()
    expect(zoom(v, step)?.span).toBeGreaterThan(v.span)
  })

  it('handles pixel, line and pinch deltas consistently', () => {
    const wheel = (deltaY: number, deltaMode = 0, ctrlKey = false) => wheelZoom({ deltaY, deltaMode, ctrlKey })
    expect(wheel(0)).toBe(0)
    expect(wheel(-16)).toBe(wheel(-1, 1))
    expect(wheel(5, 0, true)).toBeGreaterThan(wheel(5))
    expect(wheel(-1000)).toBe(-0.5)
  })
})

it.each([
  ['stars', 'Sirius'],
  ['clusters', 'Pleiades'],
])('ships a readable, projected %s layer', (file, name) => {
  const data = readFileSync(new URL('../../public/static/atlas/' + file + '.bin', import.meta.url))
  const rows: [number, number, number, number, string][] = JSON.parse(gunzipSync(data).toString())
  expect(rows.length).toBeGreaterThan(5000)
  expect(rows.some((row) => row[4] === name)).toBe(true)
  expect(rows.every(([x, y, d]) => Math.hypot(x, y) <= d + 0.6)).toBe(true)
})
