import * as THREE from 'three'
import { RADIANCE_LAYER } from '../renderLayers.js'
import type { GiantLayer } from './GiantClouds.js'
import optics from './uranusRings.glsl?raw'

const d = Math.PI / 180
const node = (ra: number) => new THREE.Vector3(-Math.sin(d * ra), Math.cos(d * ra), 0)
const pole = (ra: number, dec: number) =>
  new THREE.Vector3(Math.cos(d * ra) * Math.cos(d * dec), Math.sin(d * ra) * Math.cos(d * dec), Math.sin(d * dec))
const momentum = pole(77.311327, 15.172795)
const ascending = node(77.311327)
const north = pole(257.311, -15.175)
const zero = node(257.311)
const quarter = north.clone().cross(zero)
const quadrature = momentum.clone().cross(ascending)

/** French et al. 2024, Tables 5–6. Longitude from the ascending node of the
 * positive angular-momentum plane on the J2000 equator. Project into the
 * pck00011 IAU frame, including the opposite pole and retrograde spin.
 * Both viewers supply seconds past J2000 TDB, including arbitrary time jumps. */
export function uranusPeriapse(et: number, out = new THREE.Vector2()) {
  const phi = d * (307.076 + 1.3632575 * ((et + 440208000) / 86400))
  const c = Math.cos(phi),
    s = Math.sin(phi)
  const x = c * ascending.dot(zero) + s * quadrature.dot(zero)
  const y = c * ascending.dot(quarter) + s * quadrature.dot(quarter)
  const w = d * (203.81 - 501.1600928 * (et / 86400))
  return out.set(x * Math.cos(w) + y * Math.sin(w), y * Math.cos(w) - x * Math.sin(w)).normalize()
}

/** One physical sheet and one receiver, sharing illumination in IAU_URANUS.
 * The larger carrier supplies filter margin beyond the 51,603.816 km excursion.
 * It never participates in focus, picking or weather resolution selection. */
export function createUranusRings(
  globe: THREE.Mesh<THREE.BufferGeometry, THREE.Material>,
  enabled: boolean,
  energy: THREE.Uniform<number>,
) {
  const uniforms = {
    uLight: new THREE.Uniform(new THREE.Vector3(1, 0, 0)),
    uObserver: new THREE.Uniform(new THREE.Vector3()),
    uSolar: new THREE.Uniform(695700 / 2.88e9),
    uApse: new THREE.Uniform(uranusPeriapse(0)),
    uSupport: new THREE.Uniform(new THREE.Vector3(0, 0, 1)),
    uShadows: new THREE.Uniform(enabled),
    energy,
  }
  const sheet = new THREE.Mesh(
    new THREE.RingGeometry(37000 / 25362, 55800 / 25362, 1024),
    new THREE.ShaderMaterial({
      uniforms,
      transparent: true,
      premultipliedAlpha: true,
      side: THREE.DoubleSide,
      depthWrite: false,
      vertexShader: `
        #include <common>
        #include <logdepthbuf_pars_vertex>
        varying vec3 ringLocal;
        uniform vec3 uSupport;
        void main(){
          ringLocal=position;
          vec3 p=vec3(position.xy,dot(position.xy,uSupport.xy));
          vec4 mvPosition=modelViewMatrix*vec4(p,1.);
          gl_Position=projectionMatrix*mvPosition;
          #include <logdepthbuf_vertex>
        }`,
      fragmentShader: '#include <common>\n#include <logdepthbuf_pars_fragment>\n' + optics,
    }),
  )
  sheet.name = 'Uranus rings'
  sheet.material.forceSinglePass = true
  sheet.raycast = () => {}
  sheet.layers.set(RADIANCE_LAYER)
  sheet.visible = enabled
  if (enabled) globe.add(sheet)
  const inverse = new THREE.Matrix4(),
    pixels = new THREE.Vector2(),
    worldLight = new THREE.Vector3(1, 0, 0)
  let epoch = 0
  function pose(camera: THREE.Camera) {
    inverse.copy(globe.matrixWorld).invert()
    uniforms.uObserver.value.setFromMatrixPosition(camera.matrixWorld).applyMatrix4(inverse).multiplyScalar(25362)
    uniforms.uLight.value.copy(worldLight).transformDirection(inverse)
  }
  sheet.onBeforeRender = (renderer, _scene, camera) => {
    // The globe can be culled while a close-up of Epsilon still fills the frame.
    pose(camera)
    const e = uniforms.uObserver.value,
      distance = e.length()
    const height = renderer.getDrawingBufferSize(pixels).y
    const support = Math.min(0.035, (1.7 * distance) / (25559 * height * camera.projectionMatrix.elements[5]))
    const opening = Math.abs(e.z) / Math.max(distance, 1e-8)
    const tilt = (-Math.sign(e.z) * Math.max(0, support - opening)) / Math.max(0.001, Math.hypot(e.x, e.y))
    uniforms.uSupport.value.set(e.x * tilt, e.y * tilt, opening / Math.max(1e-9, support, opening))
  }
  return {
    uniforms,
    pose,
    receiver: '#define RECEIVER\n' + optics + '\n',
    update(sun: THREE.Vector3, et: number, distance?: number) {
      worldLight.copy(sun)
      uniforms.uSolar.value = 695700 / (distance && distance > 695700 ? distance : 2.88e9)
      if (et !== epoch) {
        epoch = et
        uranusPeriapse(et, uniforms.uApse.value)
      }
    },
    display(layer: GiantLayer) {
      sheet.visible = enabled && (layer === 'all' || layer === 'rings')
      uniforms.uShadows.value = enabled && (layer === 'all' || layer === 'ringShadow')
      globe.material.visible = layer !== 'rings'
    },
    dispose() {
      sheet.removeFromParent()
      sheet.geometry.dispose()
      sheet.material.dispose()
    },
  }
}
