import { PerspectiveCamera, Vector3 } from 'three'
import { expect, it } from 'vitest'
import { CameraController } from '../controls/CameraController.js'
import { KEPLER47_SCENE } from './kepler47.js'

const { viewer } = KEPLER47_SCENE
const fit = viewer.scalePresets.solar.cameraPose
it.each([0.36, 0.448, 0.75, 1, 1.624, 2.4])('fits the complete orbital envelope at aspect %f', (aspect) => {
  for (const fov of [30, 50, 90]) {
    const pose = fit(aspect, fov)
    const camera = new PerspectiveCamera(fov, aspect, 0.001, 5000)
    new CameraController(pose, { orbitUp: viewer.orbitUp, ...viewer.radiusLimits }).applyToCamera(camera)
    camera.updateMatrixWorld()
    let extent = 0
    for (const y of [-7, 7]) {
      for (let i = 0; i < 360; i++) {
        const a = (i * Math.PI) / 180
        const p = new Vector3(158 * Math.cos(a), y, 158 * Math.sin(a)).project(camera)
        extent = Math.max(extent, Math.abs(p.x), Math.abs(p.y))
      }
    }
    expect(extent).toBeCloseTo(0.82, 3)
  }
})

it('adapts an untouched preset to a phone but leaves a manual orbit alone', () => {
  const camera = new PerspectiveCamera(50, 1.6)
  const pose = () => fit(camera.aspect, camera.fov)
  const controller = new CameraController(pose(), { orbitUp: viewer.orbitUp, ...viewer.radiusLimits })
  const resize = controller.compose(camera, pose)
  camera.aspect = 0.45
  resize()
  expect(controller.snapshot()).toEqual(pose())
  controller.orbit(0.2, 0)
  const manual = controller.snapshot()
  camera.aspect = 1.7
  resize()
  expect(controller.snapshot()).toEqual(manual)
})
