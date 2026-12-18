import * as THREE from 'three'
import { CameraController, type CameraControllerState } from '../controls/CameraController.js'

const solHomePoses = {
  MERCURY: CameraController.stateFromPose({
    // Distance-to-target: 0.0256
    position: new THREE.Vector3(0.00448183711556181, -0.02003644828133515, -0.01529097368838735),
    quaternion: new THREE.Quaternion(0.889, 0.095, 0.048, 0.446),
    target: new THREE.Vector3(0, 0, 0),
  }),
  VENUS: CameraController.stateFromPose({
    position: new THREE.Vector3(-0.0342, 0.022, 0.0062),
    quaternion: new THREE.Quaternion(-0.312, 0.572, 0.666, -0.363),
    target: new THREE.Vector3(0, 0, 0),
  }),
  EARTH: CameraController.stateFromPose({
    position: new THREE.Vector3(0.0137, 0.0294, 0.0095),
    quaternion: new THREE.Quaternion(0.13, 0.585, 0.782, 0.174),
    target: new THREE.Vector3(0, 0, 0),
  }),
  MOON: CameraController.stateFromPose({
    position: new THREE.Vector3(-0.0095, -0.0013, -0.0008),
    quaternion: new THREE.Quaternion(0.604, -0.419, -0.386, 0.557),
    target: new THREE.Vector3(0, 0, 0),
  }),
  MARS: CameraController.stateFromPose({
    position: new THREE.Vector3(0.018, 0.0093, -0.0026),
    quaternion: new THREE.Quaternion(0.357, 0.671, 0.574, 0.305),
    target: new THREE.Vector3(0, 0, 0),
  }),
} satisfies Record<string, CameraControllerState>

/** Sol home poses in world units, with each target at the rebased origin. */
export const SOL_HOME_POSES: ReadonlyMap<string, CameraControllerState> = new Map(Object.entries(solHomePoses))
