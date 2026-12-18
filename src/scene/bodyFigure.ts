import { SphereGeometry } from 'three'

import type { BodyAppearanceStyle } from './SceneModel.js'

/**
 * Local +Z is north. The parent scale is one mean radius, so an oblate
 * surface must flatten the vertices, never the transform shared by rings.
 */
export function createBodyGeometry(appearance: BodyAppearanceStyle, layer = false) {
  const { figure, surface } = appearance
  // A 192-segment silhouette has <0.14 px chord error at a radius of 1,000 px.
  const segments = figure ? (surface.highDetail ? 256 : 192) : !layer && surface.highDetail ? 96 : 48
  const geometry = new SphereGeometry(1, segments, segments / 2)
  geometry.rotateX(Math.PI / 2)
  if (figure) {
    const a = figure.equatorialRadiusKm / figure.meanRadiusKm
    const c = figure.polarRadiusKm / figure.meanRadiusKm
    // Three transforms normals with the inverse transpose. The normal,
    // rather than a radius vector, defines the planetographic latitude.
    geometry.scale(a, a, c)
    const { uv, normal } = geometry.attributes
    for (let i = 0; i < uv.count; ++i) {
      const latitude = Math.atan2(normal.getZ(i), Math.hypot(normal.getX(i), normal.getY(i)))
      uv.setY(i, 0.5 + latitude / Math.PI)
    }
    geometry.computeBoundingBox()
    geometry.computeBoundingSphere()
  }
  return geometry
}
