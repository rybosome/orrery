varying vec3 veilN, veilEye, veilL;
varying vec2 veilUV;
uniform sampler2D veilLower, veilOptics, veilInset;
uniform bool veilReady, veilSurvey;
uniform float veilGap;
uniform vec2 veilSurveyCenter;
#ifdef VEIL_RELIEF
varying float veilRadius;
uniform float veilRise;
uniform vec3 veilBase, veilCrest;
float veilHeight = 0.;
#endif

vec2 deckUV(vec3 p) {
  float u = .5 + atan(p.y, p.x) / 6.28318530718;
  // Choose the copy nearest the mesh UV so derivatives stay local across ±180°.
  return vec2(u + floor(veilUV.x - u + .5), .5 + asin(clamp(p.z, -1., 1.)) / 3.14159265359);
}

// Every ray uses the same footprint and falloff.
vec4 crossing(vec2 uv) {
  if (!veilSurvey) return vec4(0.);
  vec2 q = (uv - veilSurveyCenter) * (360./32.);
  float weight = 1. - smoothstep(.39, .49, max(abs(q.x), abs(q.y)));
  return vec4(texture2D(veilInset, q + .5).rgb, weight);
}

vec3 opticsAt(vec2 uv) {
  vec3 fields = texture2D(veilOptics, uv).rgb;
  vec4 local = crossing(uv);
#ifdef VEIL_RELIEF
  fields = mix(fields, local.rgb, local.a);
#else
  fields.rg = mix(fields.rg, local.rg, local.a);
#endif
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
#ifdef VEIL_RELIEF
  vec3 lower = texture2D(veilLower, uv).rgb;
#else
  // On b, the last channel encodes the lower deck's pigment instead.
  vec4 local = crossing(uv);
  vec3 dye = (vec3(17.,58.,66.) + local.b * vec3(71.,77.,74.)) / 255.;
  vec3 lower = mix(texture2D(veilLower, uv).rgb, pow((dye+.055)/1.055,vec3(2.4)), local.a);
#endif
  lower *= 1. - .78 * shade * smoothstep(0., .12, cosine);
  vec3 fields = opticsAt(deckUV(n));
#ifdef VEIL_RELIEF
  veilHeight = fields.r * fields.b * veilRise;
  vec3 upper = fields.g * mix(veilBase, veilCrest, fields.b);
#else
  vec3 upper = fields.g * mix(vec3(1.,.995,.989), vec3(1.,.625,.36), fields.b);
#endif
  // The ray misses the inner deck right at the limb.
#ifdef VEIL_RELIEF
  // Continue the haze across the narrow tangency zone.
  float cover = mix(max(fields.r,.23), fields.r, smoothstep(0., .015, disc));
#else
  float cover = mix(1., fields.r, smoothstep(0., .025, disc));
#endif
  return mix(lower, upper, cover);
}
