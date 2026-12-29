#include <common>
#include <logdepthbuf_pars_vertex>
varying vec3 vEyeLocal;
varying vec3 vRayPoint;
varying vec3 vSunLocal;
uniform vec3 toSun;
void main() {
  // Body scale is uniform. Its physical flattening lives in the vertices.
  mat3 M = mat3(modelViewMatrix);
  vec3 eye = (-modelViewMatrix[3].xyz * M) / dot(M[0], M[0]);
  const float eq = 24764./24622.;
  vEyeLocal = eye / eq;
  vSunLocal = normalize((mat3(viewMatrix) * toSun) * M);

  // Supply fragments just beyond the tangent. Move only the rim in the
  // image plane, so camera-space vertex depths and CPU picks stay physical.
  vec3 sight = normalize(vec3(M[0].z, M[1].z, M[2].z));
  float reach = length(vEyeLocal * vec3(1.,1.,24764./24341.));
  float rim = 1. - smoothstep(.14,.36,abs(dot(normal,normalize(eye-position))));
  float pad = rim * clamp(.25*(reach-1.),0.,.016);
  vec3 carrier = position + pad * (position - sight * dot(position,sight));
  vRayPoint = carrier / eq;
  vec4 mvPosition = modelViewMatrix * vec4(carrier,1.);
  gl_Position = projectionMatrix * mvPosition;
  #include <logdepthbuf_vertex>
}
