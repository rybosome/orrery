import { readFileSync } from 'node:fs'
import { gunzipSync } from 'node:zlib'
import { Object3D, PerspectiveCamera } from 'three'
import { describe, expect, it } from 'vitest'
import { galacticNorth, projectDestination, kepler, route, sun, trappist, systems } from './systems'
import { centerDistance, galaxy, layoutSkyMarkers, nearby, overview, pan, step, wheelZoom, zoom } from './view'

describe('sky directions', () => {
  it('leaves clear and occulted directions alone', () => {
    const a = { x: 100, y: 50 }
    const b = { x: 100, y: 130 }
    for (const points of [
      [a, b],
      [null, b],
      [a, null],
      [null, null],
    ]) {
      expect(layoutSkyMarkers(points, 320, 640)).toBe(points)
    }
  })

  it('separates coincident directions even at corners, preserving the original projections', () => {
    for (const origin of [
      { x: 0, y: 0 },
      { x: 320, y: 640 },
    ]) {
      const [left, right] = layoutSkyMarkers([origin, origin], 320, 640)
      expect(right!.x - left!.x).toBeGreaterThanOrEqual(44)
      expect(left!.x).toBeGreaterThanOrEqual(44)
      expect(right!.x).toBeLessThanOrEqual(320 - 44)
      expect(left!.y).toBeGreaterThanOrEqual(36)
      expect(left!.y).toBeLessThanOrEqual(640 - 36)
    }
    const points = [
      { x: 163, y: 302 },
      { x: 157, y: 298 },
    ]
    expect(layoutSkyMarkers(points, 320, 640)).toEqual([
      { x: 200, y: 300, source: points[0] },
      { x: 120, y: 300, source: points[1] },
    ])
    expect(points[0]).toEqual({ x: 163, y: 302 })
  })

  it.each(systems.flatMap((home) => systems.filter((t) => t !== home).map((target) => ({ home, target }))))(
    'projects $home.name to $target.name and honors foreground bodies',
    ({ home, target }) => {
      const { direction } = route(home, target)
      const camera = new PerspectiveCamera(50, 1, 0.001, 10)
      camera.position.set(32, 19, 73)
      camera.lookAt(camera.position.clone().add(direction))
      camera.updateMatrixWorld()
      const p = projectDestination(direction, camera, [])
      expect(p?.x).toBeCloseTo(0.5)
      expect(p?.y).toBeCloseTo(0.5)
      const body = new Object3D()
      body.position.copy(camera.position).addScaledVector(direction, 6)
      expect(projectDestination(direction, camera, [body])).toBeNull()
      body.position.addScaledVector(direction, -12)
      expect(projectDestination(direction, camera, [body])).toEqual(p)
      camera.lookAt(body.position)
      camera.updateMatrixWorld()
      expect(projectDestination(direction, camera, [])).toBeNull()
    },
  )

  it('distinguishes the Galactic projection from the 3D separation', () => {
    expect(route(sun, trappist).projected).toBeCloseTo(22.27)
    expect(route(sun, trappist).distance).toBeCloseTo(40.5)
    expect(route(sun, kepler).projected).toBeCloseTo(3274.17)
    expect(route(sun, kepler).distance).toBeCloseTo(3343.17)
    expect(route(kepler, trappist).projected).toBeCloseTo(3252.26)
    expect(route(kepler, trappist).distance).toBeCloseTo(3328.77)
    expect((route(kepler, sun).direction.angleTo(route(kepler, trappist).direction) * 180) / Math.PI).toBeCloseTo(0.65)
    for (const home of [trappist, kepler]) {
      expect(route(home, sun).direction.z).toBeCloseTo(1, 10)
      expect(galacticNorth(home).length()).toBeCloseTo(1, 10)
      for (const target of systems.filter((s) => s !== home)) {
        const trip = route(home, target)
        expect(trip.distance).toBeCloseTo(route(target, home).distance)
        expect(trip.direction.dot(galacticNorth(home))).toBeCloseTo(
          target.position.clone().sub(home.position).normalize().dot(galacticNorth(sun)),
          10,
        )
      }
    }
    expect((Math.asin(galacticNorth(kepler).z) * 180) / Math.PI).toBeCloseTo(-11.66115, 4)
  })
})

describe('atlas motion', () => {
  it.each([sun, trappist])('centers $name and follows the same zoom path in both directions', (home) => {
    let v = overview(home)
    expect(v).toEqual({ x: home.x, y: home.y, span: nearby })
    for (let i = 0; i < 17; i++) {
      const next = zoom(home, v, step)!
      expect(next.span).toBeGreaterThan(v.span)
      expect(next.x).toBeCloseTo(overview(home, next.span).x)
      expect(next.y).toBeCloseTo(overview(home, next.span).y)
      v = next
    }
    expect(v.x).toBeCloseTo(0)
    expect(v.y).toBe(-centerDistance)
    expect(v.span).toBe(galaxy)
    while (v.span > nearby) {
      v = zoom(home, v, -step)!
      expect(v.x).toBeCloseTo(overview(home, v.span).x)
      expect(v.y).toBeCloseTo(overview(home, v.span).y)
    }
    expect(zoom(home, v, -50)?.span).toBe(4)
  })

  it('opens both regions in the Kepler field and returns from either zoom path', () => {
    const field = overview(kepler)
    expect(field.span).toBe(5000)
    for (const system of systems) {
      expect(Math.abs(field.x - system.x)).toBeLessThan(0.4 * field.span)
      expect(Math.abs(field.y - system.y)).toBeLessThan(0.4 * field.span)
      expect(overview(system, field.span)).toEqual(field)
    }
    expect(zoom(kepler, field, -step)!.x).toBeLessThan(field.x)
    expect(zoom(kepler, field, -5)).toBeNull()
    let local = overview(sun)
    while (local.span < field.span) {
      local = zoom(kepler, local, step)!
      expect(local.x).toBeCloseTo(overview(sun, local.span).x)
    }
  })

  it('keeps a star under the pointer when zooming in for a closer look', () => {
    const v = overview(sun)
    const offset = { x: (trappist.x - v.x) / v.span, y: (trappist.y - v.y) / v.span }
    const next = zoom(sun, v, -step, offset)!
    expect((trappist.x - next.x) / next.span).toBeCloseTo(offset.x)
    expect((trappist.y - next.y) / next.span).toBeCloseTo(offset.y)
  })

  it('bounds panning and stops short of imaginary local detail in a distant arm', () => {
    const v = pan(overview(sun, 20000), 1e7, 0)
    expect(v.x).toBeLessThan(40000)
    expect(zoom(sun, v, -step)).toBeNull()
    expect(zoom(sun, v, step)?.span).toBeGreaterThan(v.span)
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
