import * as THREE from 'three'

export type OrbitUp = 'y' | 'z'

/** Express a world vector in the controller's right-handed, Z-up orbit frame. */
function toOrbitFrame(vector: THREE.Vector3, up: OrbitUp) {
  return up === 'y' ? new THREE.Vector3(vector.x, -vector.z, vector.y) : vector
}

export type CameraControllerState = {
  target: THREE.Vector3
  radius: number
  yaw: number
  pitch: number
  // Free-look offset state
  lookYaw: number
  lookPitch: number
  lookRoll: number
}

export type CameraPose = {
  /** Camera position in world coordinates. */
  position: THREE.Vector3
  /** Camera world-space orientation quaternion. */
  quaternion: THREE.Quaternion
  /** World-space look target (defaults to origin). */
  target?: THREE.Vector3
}

/**
 * Orbital camera controller (target + spherical angles) with optional free-look offset.
 */
export class CameraController {
  target: THREE.Vector3
  radius: number
  yaw: number
  pitch: number

  // Free-look offset (applied AFTER lookAt)
  lookYaw: number = 0
  lookPitch: number = 0
  lookRoll: number = 0

  readonly orbitUp: OrbitUp
  minRadius: number
  maxRadius: number
  private readonly minPitch: number
  private readonly maxPitch: number

  // Clamp free-look pitch to avoid flipping
  private readonly minLookPitch: number = -Math.PI / 2 + 0.01
  private readonly maxLookPitch: number = Math.PI / 2 - 0.01

  /**
   * Create a controller from an initial snapshot and optional clamp limits.
   */
  constructor(
    state: CameraControllerState,
    opts?: {
      orbitUp?: OrbitUp
      minRadius?: number
      maxRadius?: number
      minPitch?: number
      maxPitch?: number
    },
  ) {
    this.orbitUp = opts?.orbitUp ?? 'z'
    // Always own our own target vector so external snapshots/presets stay immutable.
    this.target = state.target.clone()
    this.radius = state.radius
    this.yaw = state.yaw
    this.pitch = state.pitch
    this.lookYaw = state.lookYaw ?? 0
    this.lookPitch = state.lookPitch ?? 0
    this.lookRoll = state.lookRoll ?? 0

    // Default zoom limits. These are intentionally wide so:
    // - small bodies like Mercury can fill the view when zoomed in
    // - the full solar system can fit comfortably when zoomed out
    this.minRadius = opts?.minRadius ?? 0.005
    this.maxRadius = opts?.maxRadius ?? 500

    // Keep pitch away from the poles so orbit math stays stable.
    this.minPitch = opts?.minPitch ?? -Math.PI / 2 + 0.01
    this.maxPitch = opts?.maxPitch ?? Math.PI / 2 - 0.01

    this.clampState()
  }

  /**
   * Create a controller by inferring orbit parameters from a world-space camera pose.
   */
  static fromCamera(camera: THREE.Camera, target = new THREE.Vector3(0, 0, 0), orbitUp: OrbitUp = 'z') {
    const offset = toOrbitFrame(camera.position.clone().sub(target), orbitUp)
    const radius = offset.length() || 1

    // Z-up orbit:
    // - yaw: azimuth around +Z axis, 0 at +X
    // - pitch: elevation from the XY plane toward +Z
    const yaw = Math.atan2(offset.y, offset.x)
    const pitch = Math.asin(THREE.MathUtils.clamp(offset.z / radius, -1, 1))

    return new CameraController({ target, radius, yaw, pitch, lookYaw: 0, lookPitch: 0, lookRoll: 0 }, { orbitUp })
  }

  /**
   * Derive a `CameraControllerState` from a world-space camera pose.
   *
   * The controller applies its free-look offset *after* `camera.lookAt(target)` via:
   * `rotateY(lookYaw) -> rotateX(lookPitch) -> rotateZ(lookRoll)`.
   *
   * This helper computes the offset quaternion relative to the deterministic base
   * `lookAt` orientation and decomposes it using the matching intrinsic Euler
   * order (`'YXZ'`).
   */
  static stateFromPose(pose: CameraPose, orbitUp: OrbitUp = 'z'): CameraControllerState {
    const target = pose.target?.clone() ?? new THREE.Vector3(0, 0, 0)
    const offset = toOrbitFrame(pose.position.clone().sub(target), orbitUp)
    const radius = offset.length() || 1

    // Z-up orbit:
    // - yaw: azimuth around +Z axis, 0 at +X
    // - pitch: elevation from the XY plane toward +Z
    const yaw = Math.atan2(offset.y, offset.x)
    const pitch = Math.asin(THREE.MathUtils.clamp(offset.z / radius, -1, 1))

    // Deterministic base orientation produced by `lookAt`.
    const tmp = new THREE.PerspectiveCamera()
    if (orbitUp === 'z') tmp.up.set(0, 0, 1)
    tmp.position.copy(pose.position)
    tmp.lookAt(target)
    const baseQuat = tmp.quaternion.clone().normalize()

    const desiredQuat = pose.quaternion.clone().normalize()

    // desired = base * offset  =>  offset = base^-1 * desired
    const offsetQuat = baseQuat.clone().invert().multiply(desiredQuat)

    // Match `applyToCamera`'s rotateY -> rotateX -> rotateZ.
    const euler = new THREE.Euler().setFromQuaternion(offsetQuat, 'YXZ')

    return {
      target,
      radius,
      yaw,
      pitch,
      lookYaw: euler.y,
      lookPitch: euler.x,
      lookRoll: euler.z,
    }
  }

  /** Star framing uses the same local azimuth and elevation as orbit gestures. */
  toOrbitFrame(vector: THREE.Vector3) {
    return toOrbitFrame(vector, this.orbitUp)
  }

  /** Older shared views always encoded Z-up angles, even in Y-up systems. */
  restoreSharedView(state: CameraControllerState, up: OrbitUp = 'z') {
    if (up === this.orbitUp) return this.restore(state)
    const camera = new THREE.PerspectiveCamera()
    camera.up.set(0, 0, 1)
    new CameraController(state, { orbitUp: up, minRadius: this.minRadius, maxRadius: this.maxRadius }).applyToCamera(
      camera,
    )
    this.restore(
      CameraController.stateFromPose(
        { position: camera.position, quaternion: camera.quaternion, target: state.target },
        this.orbitUp,
      ),
    )
  }

  /** Clamp radius/pitch (and free-look pitch) to configured limits. */
  clampState() {
    this.radius = THREE.MathUtils.clamp(this.radius, this.minRadius, this.maxRadius)
    this.pitch = THREE.MathUtils.clamp(this.pitch, this.minPitch, this.maxPitch)
    this.lookPitch = THREE.MathUtils.clamp(this.lookPitch, this.minLookPitch, this.maxLookPitch)
  }

  /** Update zoom limits and clamp the current radius to the new range. */
  setRadiusLimits(limits: { minRadius?: number; maxRadius?: number }) {
    if (limits.minRadius != null) this.minRadius = limits.minRadius
    if (limits.maxRadius != null) this.maxRadius = limits.maxRadius
    this.clampState()
  }

  /**
   * Apply the controller state to a Three.js camera (position + lookAt + free-look offset).
   */
  applyToCamera(camera: THREE.Camera) {
    this.clampState()

    const cosPitch = Math.cos(this.pitch)

    const offset = new THREE.Vector3(
      this.radius * cosPitch * Math.cos(this.yaw),
      this.radius * cosPitch * Math.sin(this.yaw),
      this.radius * Math.sin(this.pitch),
    )

    if (this.orbitUp === 'y') {
      offset.set(offset.x, offset.z, -offset.y)
      camera.up.set(0, 1, 0)
    }
    camera.position.copy(this.target).add(offset)
    camera.lookAt(this.target)

    // Apply free-look offset (yaw/pitch/roll) to camera quaternion
    // Order: yaw (Y in camera space) -> pitch (X in camera space) -> roll (Z in camera space)
    if (this.lookYaw !== 0 || this.lookPitch !== 0 || this.lookRoll !== 0) {
      // Apply rotations in camera's local space
      // For a Z-up world with camera.up = (0,0,1):
      // - lookYaw: rotate around camera's up axis (world Z projected, but we use camera local Y)
      // - lookPitch: rotate around camera's right axis (local X)
      // - lookRoll: rotate around camera's forward axis (local Z)
      camera.rotateY(this.lookYaw)
      camera.rotateX(this.lookPitch)
      camera.rotateZ(this.lookRoll)
    }
  }

  /** Refit on resize while the camera still matches the authored view. */
  compose(camera: THREE.PerspectiveCamera, makePose: () => CameraControllerState) {
    let pose = makePose()
    this.restore(pose)
    this.applyToCamera(camera)
    const fov = camera.fov
    let active = true
    return () => {
      if (!active) return
      if (
        camera.fov !== fov ||
        !this.target.equals(pose.target) ||
        (['radius', 'yaw', 'pitch', 'lookYaw', 'lookPitch', 'lookRoll'] as const).some((key) => this[key] !== pose[key])
      ) {
        active = false
        return
      }
      pose = makePose()
      this.restore(pose)
      this.applyToCamera(camera)
    }
  }

  /** Take an immutable snapshot of the controller state (safe to store as a preset). */
  snapshot(): CameraControllerState {
    return {
      target: this.target.clone(),
      radius: this.radius,
      yaw: this.yaw,
      pitch: this.pitch,
      lookYaw: this.lookYaw,
      lookPitch: this.lookPitch,
      lookRoll: this.lookRoll,
    }
  }

  /** Restore controller state from a previously captured snapshot. */
  restore(state: CameraControllerState) {
    this.target.copy(state.target)
    this.radius = state.radius
    this.yaw = state.yaw
    this.pitch = state.pitch
    this.lookYaw = state.lookYaw ?? 0
    this.lookPitch = state.lookPitch ?? 0
    this.lookRoll = state.lookRoll ?? 0
    this.clampState()
  }

  /** Recenter on the target with the north end of the orbit axis up. */
  resetLookOffset(orbitalNorth: THREE.Vector3) {
    this.lookYaw = 0
    this.lookPitch = 0
    // Kepler-47's pole is near -Y, but its saved orbit angles use +Y.
    this.lookRoll = orbitalNorth[this.orbitUp] < 0 ? Math.PI : 0
  }

  /** Resolve a screen-space orbit into the unrolled frame stored in shared views. */
  orbit(yaw: number, pitch: number) {
    const c = Math.cos(this.lookRoll)
    const s = Math.sin(this.lookRoll)
    this.yaw += c * yaw - s * pitch
    this.pitch += s * yaw + c * pitch
    this.clampState()
  }

  /**
   * Updates the free-look offset based on pixel deltas.
   * This adjusts the view orientation without changing the orbit position.
   *
   * @param dxPx - Horizontal pixel delta (positive = drag right)
   * @param dyPx - Vertical pixel delta (positive = drag down)
   * @param sensitivity - Radians per pixel (default: 0.003)
   */
  applyFreeLookDelta(dxPx: number, dyPx: number, sensitivity: number = 0.003) {
    // The camera looks down local -Z, so positive look yaw points left.
    const c = Math.cos(this.lookRoll)
    const s = Math.sin(this.lookRoll)
    this.lookYaw += (c * dxPx - s * dyPx) * sensitivity
    this.lookPitch -= (s * dxPx + c * dyPx) * sensitivity
    this.clampState()
  }

  /**
   * Applies a roll delta to the camera view.
   *
   * @param deltaRad - Roll angle in radians (positive = clockwise when looking forward)
   */
  applyRollDelta(deltaRad: number) {
    this.lookRoll += deltaRad
    // Wrap roll to [-PI, PI] to avoid accumulating large values
    while (this.lookRoll > Math.PI) this.lookRoll -= 2 * Math.PI
    while (this.lookRoll < -Math.PI) this.lookRoll += 2 * Math.PI
  }

  /**
   * Pans the camera target in the camera plane based on screen-space pixel deltas.
   *
   * This updates `target` only; call `applyToCamera()` afterwards.
   */
  pan(dxPx: number, dyPx: number, camera: THREE.PerspectiveCamera, viewport: { width: number; height: number }) {
    const height = viewport.height || 1

    // Convert pixels -> world units at the target plane.
    const fovRad = THREE.MathUtils.degToRad(camera.fov)
    const worldPerPx = (2 * this.radius * Math.tan(fovRad / 2)) / height

    // Dragging right should move the scene right (camera left), so invert X.
    const panX = -dxPx * worldPerPx
    const panY = dyPx * worldPerPx

    // camera.up is the lookAt reference, before the portrait or user roll.
    this.target.add(new THREE.Vector3(panX, panY, 0).applyQuaternion(camera.quaternion))
  }
}
