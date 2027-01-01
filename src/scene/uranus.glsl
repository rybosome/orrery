// OPAL rotation B, 10 Nov 2022. Fixed haze and cloud fields in IAU_URANUS.
// Only the illumination responds to the Sun and the observer.
#include <common>
#include <logdepthbuf_pars_fragment>
varying vec3 vN, vEye;
varying vec2 vWeather;
uniform sampler2D fields;
uniform vec3 toSun;
uniform bool loaded, calibrated;
uniform float oblique, energy;

float bell(float x,float sigma) {
  float t=x/sigma;
  return exp(-.5*t*t);
}

// Preserve the project exposure control after the nominal ACES-like display fit.
vec3 cameraInput(vec3 y) {
  vec3 h=max(y-.82,0.);
  y=min(y,vec3(.82))+.098*h/(.098+h);
  vec3 a=2.51-2.43*y,b=.03-.59*y;
  return (sqrt(b*b+.56*a*y)-b)/(3.*a);
}

void main(){
  #include <logdepthbuf_fragment>
  vec3 n=normalize(vN), eye=normalize(vEye), light=normalize(mat3(viewMatrix)*toSun);
  float mu=clamp(dot(n,eye),0.,1.);
  float d=dot(n,light);
  float sun=max(d,0.)+.010*pow(max(0.,1.-abs(d)/.04),2.);
  // Slant path suppresses fine structure near the limb and terminator.
  float path=inversesqrt(.0025+.9975*mu*mu)+inversesqrt(.0025+.9975*sun*sun);
  float weight=exp(-.045*(path-2.));

  // Linear data, texel centers north to south. The broad analytic haze is
  // present before the first fetch, on missing maps and between detail levels.
  vec3 field=vec3(0.);
  if(loaded)field=(255.*texture2D(fields,vWeather).rgb-vec3(128.,128.,0.))/vec3(64., 1536., 176.);
  float v=180.*(vWeather.y-.5)+field.r;
  float cap=.28*smoothstep(5.,44.,v)+.56*smoothstep(32.5,57.5,v)+.16*smoothstep(43.,68.,v);
  vec3 c=vec3(.618,.874,1.)+vec3(.159,.071,-.009)*cap;
  c+=vec3(.014,.008,.001)*bell(v-30.8,3.8)-vec3(.013,.006,.002)*bell(v-36.8,2.);
  c+=vec3(.018,.016,.013)*bell(v-47.8,1.15);
  c+=vec3(.036,.018,-.002)*smoothstep(20.,67.,-v);
  c=mix(vec3(dot(c,vec3(.2126,.7152,.0722))),c,1.+.145*oblique);
  c+=oblique*vec3(.049,.024,.005)*(cap-.54);
  float detail=field.g;
  if(!loaded){
    float t=clamp((v-45.)/12.5,-1.,1.), g=1.-t*t;
    detail=.036*4.20136*t*g*g*g+.006*bell(v-24.,2.8)-.005*bell(v-12.,6.);
  }
  detail+=oblique*(.019*bell(v-48.,2.9)-.022*bell(v-37.,2.4)+.009*bell(v-29.,2.1)-.008*bell(v-16.,4.));
  vec3 weather=c*(1.+detail*weight)+vec3(.117,.060,.024)*field.b*weight;
  vec3 haze=mix(weather,vec3(.61,.823,.938),.56*(1.-weight));

  // Regularized colored Minnaert response with an oblique-view rolloff.
  vec3 k=vec3(.755,.801,.839);
  vec3 incidence=pow(vec3(sun),k)*pow(vec3(max(mu,.12)),(k-1.)*(1.-oblique*.94));
  float grazing=1.-.73*exp(-pow(mu/(.142+.11*oblique),1.6));
  vec3 y=(.927-.088*oblique)*haze*incidence*grazing;
  y+=vec3(.0002,.00052,.00078)*smoothstep(-.1,0.,d);
  if(uShadows)y*=1.-castOnCloud();
  gl_FragColor=vec4(energy*(calibrated?y:cameraInput(y)),1.);
  #include <colorspace_fragment>
}
