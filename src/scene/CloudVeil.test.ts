import { expect, it } from 'vitest'
import { Quaternion, Vector3 } from 'three'
import { KEPLER47_SCENE } from '../scenes/kepler47.js'
import { veilRotation } from './CloudVeil.js'

it('aims only b at the daylight eye with north up, east right and a reversible artistic day', () => {
  const veiled = KEPLER47_SCENE.bodies.filter((b) => b.style.appearance.veil)
  expect(veiled.map((b) => b.id)).toEqual(['planet-b'])
  const style = veiled[0].style.appearance.veil!
  expect(style.period).toBe(57600)
  expect(style.epoch).toBe(KEPLER47_SCENE.time.initialEtSec)
  expect(style.gap * veiled[0].style.radiusKm).toBeCloseTo(50)
  const attitude = veilRotation(style)
  const q = new Quaternion()
  const look = new Vector3(-0.237814276, -0.024450926, -2.984115984).normalize()
  const sun = new Vector3(30950243.895, -317344.791, -32677548.43).normalize()
  const east = style.north.clone().cross(look).normalize()
  expect(east.dot(sun)).toBeGreaterThan(0.74)
  const x = () => new Vector3(1, 0, 0).applyQuaternion(q)
  attitude(style.epoch, q)
  expect(x().angleTo(look)).toBeLessThan(0.002)
  expect(new Vector3(0, 0, 1).applyQuaternion(q).distanceTo(style.north)).toBeLessThan(1e-12)
  const prime = x()
  for (const turns of [1, -1, 407, -400, 0]) {
    attitude(style.epoch + turns * style.period, q)
    expect(x().distanceTo(prime)).toBeLessThan(1e-12)
  }
  for (const sign of [-1, 1]) {
    attitude(style.epoch + sign * 14400, q)
    expect(x().dot(east)).toBeCloseTo(sign, 10)
  }
})
