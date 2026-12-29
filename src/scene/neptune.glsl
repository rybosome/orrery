// Voyager 2, 14 August 1989. Color holds signed low-deck residuals about a
// common spectral albedo. The linear optical map stores cloud signal, relative
// height and haze. Both fields follow the same planetographic coordinates.
#include <common>
#include <logdepthbuf_pars_fragment>
varying vec3 vEyeLocal;
varying vec3 vRayPoint;
varying vec3 vSunLocal;
uniform sampler2D cloudColor;
uniform sampler2D opticalFields;
uniform vec3 diffuse;
uniform float energy, scaleColor;
uniform bool calibrated, loaded;
uniform int sampleLayer;

// Invert the viewer's nominal 1.5-exposure curve after protecting highlights.
// Actual exposure changes and bloom are still applied by the full-frame pass.
vec3 cameraInput(vec3 y) {
  vec3 h = max(y - .86, 0.);
  y = clamp(y, 0., .86) + .132 * h / (.132 + h);
  vec3 a = 2.51 - 2.43 * y;
  vec3 b = .03 - .59 * y;
  return (sqrt(b*b + .56*a*y) - b) / (3.*a);
}

void main() {
  #include <logdepthbuf_fragment>
  // Intersect in a unit sphere stretched from the one-bar ellipsoid.
  // A point on the carrier is near the globe even for distant eyes, so
  // the discriminant avoids subtracting nearly equal large distances.
  vec3 invAxes = vec3(1.,1.,24764./24341.);
  vec3 eye = vEyeLocal*invAxes;
  vec3 D = normalize((vRayPoint-vEyeLocal)*invAxes);
  vec3 impact = cross(D,cross(vRayPoint*invAxes,D));
  float delta = 1. - dot(impact,impact);
  float footprint = length(vec2(dFdx(delta),dFdy(delta)));
  // Combine the screen footprint with a small physical haze width.
  // Resolve partially covered distant pixels a little farther inboard.
  float smallDisk = smoothstep(.006,.024,footprint);
  float span = length(vec2((1.72+.42*smallDisk)*footprint,.0064));
  float coverage = smoothstep(-.5*span,.5*span,delta);
  float bias = (.10+.17*smallDisk)*footprint;
  float chord = sqrt(.5*(delta+length(vec2(delta,bias))));
  vec3 local = impact - D*chord;
  vec3 N = normalize(local*invAxes);
  float mu = clamp(dot(N,normalize(vEyeLocal-vRayPoint)),0.,1.);
  float s = dot(N,vSunLocal);
  // East-positive, planetographic UV. Remove whole turns from the
  // derivatives before choosing mip levels on either side of the seam.
  vec2 vWeather = vec2(atan(N.y,N.x)/(2.*PI),asin(clamp(N.z,-1.,1.))/PI) + .5;
  vec2 dx=dFdx(vWeather),dy=dFdy(vWeather);
  dx.x-=floor(dx.x+.5);
  dy.x-=floor(dy.x+.5);
  if (coverage<=0.)discard;
  float lobe = sqrt(s*s + .003);
  float day = .5 * (s + lobe) * smoothstep(-.07, .055, s);
  vec3 albedo = loaded ? vec3(.28892730, .46450219, .56081104) : diffuse;
  vec3 deck = loaded ? textureGrad(cloudColor,vWeather,dx,dy).rgb * scaleColor - .36 : vec3(0.);
  vec3 data = loaded ? textureGrad(opticalFields,vWeather,dx,dy).rgb : vec3(0.,.5,.5);
  vec3 upper = 2.5 * data.r * vec3(.91,.485,.235);

  // Two-way finite slant columns damp the deep weather faster than the high wisps.
  float path = inversesqrt(mu*mu + .004) + 1./lobe - 2.;
  float limb = exp(-.155 * (.88 + .24 * data.b) * path);
  float veil = exp(-.102 * (1.16 - .24 * data.g) * path);
  vec3 k = vec3(.762,.81,.868);
  vec3 law = pow(vec3(day),k) * pow(vec3(.035 + .965 * mu*mu),.5 * (k - 1.));
  float q = 1. - mu;
  law *= (1. - .43*q*q*q) * (1. - .63*exp(-mu/.083));
  float z = s / .061;
  law += .0018 + .0065*exp(-.5*z*z);
  vec3 light = law * albedo * (k + .5) * (1.015 * energy);
  vec3 result = light * (1. + deck * limb + upper * veil);
  if (sampleLayer == 1) result = light * (1. + deck * limb);
  if (sampleLayer == 2) result = light * upper * veil;
  if (sampleLayer == 3) result = vec3(1. - limb);
  if (sampleLayer == 4) result = light * (1. + deck + upper);
  if (sampleLayer == 5) result = albedo * (1. + deck + upper);
  if (sampleLayer == 6) result = vec3(data.r);
  if (sampleLayer == 7) result = vec3(data.b);
  // The foreground is composited over the sky after the display transfer.
  // Approximate the sRGB response of partial linear coverage in alpha.
  gl_FragColor = vec4(calibrated ? result * coverage : cameraInput(result), calibrated ? 1. : sqrt(coverage));
  #include <colorspace_fragment>
}
