// Cloud-deck I/F proxy. Optical data are independent of the color transfer.
#include <common>
#include <logdepthbuf_pars_fragment>
varying vec3 vN;
varying vec3 vEye;
uniform vec3 phaseGain;
varying vec2 vWeather;
uniform sampler2D cloudColor;
uniform sampler2D opticalFields;
uniform sampler2D wakeAtlas;
uniform bool hasWake;
uniform float grazing;
uniform vec3 diffuse;
uniform vec3 toSun;
uniform float energy, scaleColor;
uniform bool calibrated, loaded;
uniform int sampleLayer;

// Finite slant column through a curved atmosphere, normalized at zenith.
float column(float mu) {
  return inversesqrt(.0016 + .9984 * mu * mu);
}
// Translate calibrated linear intensities into the input space of Orrery's
// nominal ACES-like view. The actual exposure control still applies downstream.
vec3 cameraInput(vec3 y) {
  // Retain structure in the bright zones near opposition.
  vec3 highlight=max(y-.83,0.);
  y=clamp(y,0.,.83)+.16*highlight/(.16+highlight);
  vec3 a=2.51-2.43*y;
  vec3 b=.03-.59*y;
  return (sqrt(b*b+.56*a*y)-b)/(3.*a);
}
// Two registered 2:1 surveys in one square atlas. Use explicit gradients so
// divergent tile edges do not select spurious mips. Both sides fade inside
// the support of each inset, even when the UV seam is in the frame.
vec3 survey(vec3 base, vec2 origin, float width, float halfIndex, vec2 dx, vec2 dy, float fade) {
  vec2 uv=((vWeather-.5)*vec2(360.,180.)-origin)/vec2(width,width*.5);
  vec2 edge=abs(uv-.5);
  float coverage=fade*(1.-smoothstep(.42,.5,max(edge.x,edge.y)));
  if(coverage<=0.)return base;
  vec2 atlas=clamp(uv,vec2(.0005),vec2(.9995));
  atlas.y=.5*(atlas.y+halfIndex);
  vec3 color=textureGrad(wakeAtlas,atlas,dx/width,dy/width).rgb;
  return mix(base,color*scaleColor,coverage);
}
void main() {
  #include <logdepthbuf_fragment>
  vec3 N=normalize(vN), V=normalize(vEye);
  vec3 L=mat3(viewMatrix)*toSun;
  float mu=clamp(dot(N,V),0.,1.);
  float s=dot(N,L);
  float mu0=max(s,0.);
  // C1 rounded terminator without a discontinuous night-side floor.
  float day=mu0+.007*pow(max(0.,1.-abs(s)/.028),2.);
  vec3 color=loaded?texture2D(cloudColor,vWeather).rgb*scaleColor:diffuse;
  vec3 field=loaded?texture2D(opticalFields,vWeather).rgb:vec3(.35,.5,.5);
  if(hasWake){
    vec2 dx=dFdx(vWeather)*vec2(360.,180.);
    vec2 dy=dFdy(vWeather)*vec2(360.,180.);
    float fade=1.-smoothstep(.063,.144,min(length(dx),length(dy)));
    color=survey(color,vec2(40.,-30.),48.,1.,dx,dy,fade);
    color=survey(color,vec2(48.,-20.),12.,0.,dx,dy,fade);
  }
  float coverage=field.r;
  float paths=column(mu)+column(mu0);
  float forward=pow(max(0.,.5-.5*dot(V,L)),6.);
  vec3 angular=pow(vec3(day),vec3(1.,.98,.94))*pow(vec3(column(mu)),vec3(0.,.02,.06));
  // OPAL has already been corrected to a reference view. Invert the
  // representative two-way path first, preserving the observed pigment.
  vec3 tau=vec3(.032,.043,.061)*(.4+1.15*field.g);
  vec3 source=min(vec3(.70,.694,.69),color*4.);
  vec3 base=color+(color-source)*(exp(tau*2.36)-1.);
  // The two decks recover this base at the normal coverage fraction.
  vec3 separation=min(.08+.11*(.82-color)+.1*(field.b-.5),.65*base);
  vec3 deep=base-coverage*separation;
  vec3 top=base+(1.-coverage)*separation;
  float cover=1.-pow(1.-coverage,1.+.086*(paths-2.));
  vec3 deck=mix(deep,top,cover);
  vec3 trans=exp(-tau*paths);
  vec3 scatter=(1.-trans)*source*(1.+1.25*forward);
  vec3 result=deck*trans+scatter;
  if(sampleLayer==1)result=deep;
  if(sampleLayer==2)result=top*cover;
  if(sampleLayer==3)result=scatter;
  if(sampleLayer==4)result=deck;
  // The brightest part of a crescent sits inside its outer boundary.
  float tail=mu/.2248;
  result*=angular*phaseGain*energy*(1.-grazing*exp(-tail*tail*tail));
  if(sampleLayer==5)result=color;
  if(sampleLayer==6)result=vec3(coverage);
  if(sampleLayer==7)result=vec3(field.g);
  if(!calibrated)result=cameraInput(result);
  gl_FragColor=vec4(result,1.);
  #include <colorspace_fragment>
}
