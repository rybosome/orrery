varying vec3 veilN, veilEye, veilL;
varying vec2 veilUV;
uniform sampler2D veilLower, veilOptics, veilInset;
uniform bool veilReady, veilSurvey;
uniform float veilGap;

vec2 deckUV(vec3 p) {
  float u = .5 + atan(p.y, p.x) / 6.28318530718;
  // Choose the copy nearest the mesh UV so derivatives stay local across ±180°.
  return vec2(u + floor(veilUV.x - u + .5), .5 + asin(clamp(p.z, -1., 1.)) / 3.14159265359);
}

// Every ray uses the same footprint and falloff. The last channel is a
// linear pigment coordinate between the two sRGB endpoints of the lower deck.
vec4 crossing(vec2 uv) {
  if (!veilSurvey) return vec4(0.);
  vec2 q = (uv - vec2(190./360., .5)) * (360./32.);
  float weight = 1. - smoothstep(.39, .49, max(abs(q.x), abs(q.y)));
  return vec4(texture2D(veilInset, q + .5).rgb, weight);
}

vec3 opticsAt(vec2 uv) {
  vec3 fields = texture2D(veilOptics, uv).rgb;
  vec4 local = crossing(uv);
  fields.rg = mix(fields.rg, local.rg, local.a);
  return fields;
}

vec3 cloudDecks() {
  vec3 n = normalize(veilN), eye = normalize(veilEye), sun = normalize(veilL);
  float mu = max(0., dot(n, eye));
  float shell = veilGap * (2. - veilGap);
  // Nearest intersection with the lower sphere, then trace back up to A.
  float disc = mu * mu - shell;
  vec3 p = n - eye * (mu - sqrt(max(0., disc)));
  float cosine = dot(p, sun);
  vec3 hit = p + sun * (sqrt(cosine * cosine + shell) - cosine);
  float shade = opticsAt(deckUV(normalize(hit))).r;
  vec2 uv = deckUV(normalize(p));
  vec4 local = crossing(uv);
  vec3 dye = (vec3(17.,58.,66.) + local.b * vec3(71.,77.,74.)) / 255.;
  vec3 lower = mix(texture2D(veilLower, uv).rgb, pow((dye+.055)/1.055,vec3(2.4)), local.a);
  lower *= 1. - .78 * shade * smoothstep(0., .12, cosine);
  vec3 fields = opticsAt(deckUV(n));
  vec3 upper = fields.g * mix(vec3(1.,.995,.989), vec3(1.,.625,.36), fields.b);
  // The ray misses the inner deck right at the limb.
  float cover = mix(1., fields.r, smoothstep(0., .025, disc));
  return mix(lower, upper, cover);
}
