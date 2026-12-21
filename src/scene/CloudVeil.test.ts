import { expect, it } from 'vitest'
import { Quaternion, Vector3 } from 'three'
import { KEPLER47_SCENE } from '../scenes/kepler47.js'
import { veilRotation } from './CloudVeil.js'

const veiled = KEPLER47_SCENE.bodies.filter((b) => b.style.appearance.veil)
it('reserves two decks for the three planets', () => {
  expect(veiled.map((b) => b.id)).toEqual(['planet-b', 'planet-d', 'planet-c'])
})

it.each([
  {
    id: 'planet-b',
    hours: 16,
    gap: 50,
    eye: [-0.237814276, -0.024450926, -2.984115984],
    key: [30950243.895, -317344.791, -32677548.43],
    phase: 48,
  },
  {
    id: 'planet-d',
    hours: 20,
    gap: 90,
    eye: [2.568515876, -0.02363156, 1.537618103],
    key: [25328888.425, -990387.24, 100899371.05],
    phase: 45,
  },
  {
    id: 'planet-c',
    hours: 18,
    gap: 65,
    eye: [2.612043403, -0.022153649, 1.462477404],
    key: [37790361.985, -1201546.839, 133957303.554],
    phase: 45,
  },
])(
  'aims $id at its daylight eye with north up, east right and a reversible artistic day',
  ({ id, hours, gap, eye, key, phase }) => {
    const body = veiled.find((b) => b.id === id)!
    const style = body.style.appearance.veil!
    expect(style.period).toBe(hours * 3600)
    expect(style.epoch).toBe(KEPLER47_SCENE.time.initialEtSec)
    expect(style.gap * body.style.radiusKm).toBeCloseTo(gap)
    const attitude = veilRotation(style)
    const q = new Quaternion()
    const look = new Vector3().fromArray(eye).normalize()
    const sun = new Vector3().fromArray(key).normalize()
    expect((look.angleTo(sun) * 180) / Math.PI).toBeCloseTo(phase, 3)
    const east = style.north.clone().cross(look).normalize()
    expect(east.dot(sun)).toBeGreaterThan(0.7)
    const x = () => new Vector3(1, 0, 0).applyQuaternion(q)
    attitude(style.epoch, q)
    expect(x().angleTo(look)).toBeLessThan(id === 'planet-b' ? 0.002 : 0.016)
    expect(new Vector3(0, 0, 1).applyQuaternion(q).distanceTo(style.north)).toBeLessThan(1e-12)
    const prime = x()
    for (const turns of [1, -1, 407, -400, 0]) {
      attitude(style.epoch + turns * style.period, q)
      expect(x().distanceTo(prime)).toBeLessThan(1e-12)
    }
    for (const sign of [-1, 1]) {
      attitude(style.epoch + (sign * style.period) / 4, q)
      expect(x().dot(east)).toBeCloseTo(sign, 10)
    }
  },
)
