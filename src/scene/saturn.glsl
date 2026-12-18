// Honey and pearl. Position, eye and solar direction share IAU_SATURN.
// Local unit length is the equatorial radius, wavelengths are represented by RGB.
#include <common>
#include <logdepthbuf_pars_fragment>
varying vec3 local;
varying vec2 weather;
uniform sampler2D beam, cloudColor, fields;
uniform vec3 eye, sun, fallback, wedge;
uniform float polarRatio, equatorKm, energy, scaleColor, solarRadius;
uniform int sampleLayer;
uniform bool loaded, hasTable, calibrated;

vec3 stretch(vec3 p) { return vec3(p.xy,p.z/polarRatio); }

// UVIS normal optical depths were sampled at 32 elevations before binning.
// One row per fourth root of mu, then two rows for material and diagnostics. Do not
// hardware-mipmap the angular axis. Explicit gradients are in km per pixel.
struct Footprint { vec2 x; vec2 y; float blend; };
Footprint footprint(float r,float width) {
  float w=float(textureSize(beam,0).x);
  float level=clamp(log2(max(1.,width*(w/75000.))),0.,log2(w)-.0001);
  float n=exp2(round(log2(w))-floor(level));
  vec2 size=vec2(n,n*.5);
  // Level 0 occupies the top half. The geometric series below it
  // stores every smaller level side by side in less than one extra row.
  vec2 x=clamp((r-66500.)/75000.*size,vec2(.5),size-.5);
  x+=vec2(level<1.?0.:w-2.*n,w-n);
  return Footprint(x/w,vec2(level<1.?.5:34.5,34.5),fract(level));
}
vec3 row(Footprint f,float index) {
  vec2 y=1.-(f.y+index)/68.;
  return mix(textureLod(beam,vec2(f.x.x,y.x),0.).rgb,
             textureLod(beam,vec2(f.x.y,y.y),0.).rgb,f.blend);
}
// T and -dT/d log(optical depth). The signed residual in B preserves weak lines.
vec2 slant(Footprint f,float mu) {
  vec3 rgb=row(f,31.*sqrt(sqrt(clamp(mu,0.,1.))));
  return vec2(clamp(rgb.r+(rgb.b-128./255.)/254.,0.,1.),rgb.g*.36787944);
}
float pixelSpan(float r) { return length(vec2(dFdx(r),dFdy(r))); }

// Thin exponential layer above the cloud deck. In scaled space the
// tangent altitude is the closest approach minus one equatorial radius.
// Its clear-path emission and extinction apply in the opposite order
// on the near and far ansae.
vec4 limb(vec3 q,vec3 v) {
  vec3 ray=stretch(v);
  vec3 closest=q-ray*dot(q,ray)/dot(ray,ray);
  float height=length(closest)-1.;
  if(height<-.0005 || height>.010)return vec4(0.);
  vec3 n=normalize(stretch(closest));
  float alpha=1.-exp(-2.6*exp(-height/.00118));
  float s=dot(n,sun);
  float day=pow(max(0.,s+.028),.78);
  float phase=clamp(.5-.5*dot(v,sun),0.,1.);
  float forward=pow(phase,5.);
  vec3 source=mix(vec3(.93,.99,1.05),vec3(1.14,1.02,.72),forward);
  // Apply the same finite ring shadow to the near-tangent light source.
  vec3 p=vec3(closest.xy,closest.z*polarRatio);
  float z=abs(sun.z)>.0001?sun.z:.0001;
  float t=-p.z/z;
  if(hasTable&&t>0.&&t<4.&&sampleLayer!=8){
    float km=length(p.xy+t*sun.xy)*equatorKm;
    if(km>=66500.&&km<=141500.)day*=mix(.04,1.,slant(footprint(km,180.),abs(z)).x);
  }
  return vec4(alpha*day*source*(.215+.39*forward),alpha);
}
#ifdef RING_PLANE
// Signed miss distance from the forward ray in the ellipsoid's unit sphere.
// A uniform solar disk projects onto the shadow normal with this half-width.
float visibility(vec3 q) {
  vec3 l=stretch(sun);
  float t=max(-dot(q,l)/dot(l,l),0.);
  vec3 closest=q+t*l;
  float d=length(closest);
  float halfSun=solarRadius*t*length(stretch(closest/max(.000001,d)));
  float blur=length(vec2(1.123*halfSun,.66*pixelSpan(d)));
  return smoothstep(-blur-.000001,blur+.000001,d-1.);
}

vec4 ring(vec3 q,vec3 v) {
  float r=length(q.xy), km=r*equatorKm;
  float span=pixelSpan(km);
  float vis=visibility(q);
  Footprint f=footprint(km,span*.87);
  float m=max(abs(v.z),.00001);
  float s=max(abs(sun.z),.00001);
  float c=clamp(dot(v,sun),-1.,1.);
  float phase=acos(c);
  vec2 obs=slant(f,m);
  float t0=slant(f,s).x;
  float reflected=s/(m+s)*(1.-slant(f,m*s/(m+s)).x);
  float diff=m-s;
  // The equal-angle limit uses <u exp(-u)> and is continuous even
  // when interpolation of the two slant transmissions loses precision.
  float limit=slant(f,.5*(s+m)).y*2.*s/(s+m);
  float ratio=abs(diff)/(m+s);
  float through=mix(limit,max(0.,s*(obs.x-t0)/(diff>=0.?max(diff,1.e-6):min(diff,-1.e-6))),smoothstep(.035,.12,ratio));
  vec3 ice=row(f,32.);
  float back=.265+.39*exp(-phase*1.28)+.12*exp(-phase*30.);
  float x=.5-.5*c;
  vec3 properties=row(f,33.);
  float phaseFunction=back-.217*smoothstep(.29,.95,x)+.12*pow(x,80.);
  float dusty=.19+.1*pow(1.-x,4.)+.4*pow(x,4.)+4.*pow(x,18.);
  phaseFunction=mix(phaseFunction,dusty,properties.g);
  float multi=reflected*(1.-t0);
  // Average the two faces at solar plane crossing.
  float side=smoothstep(-solarRadius,solarRadius,sign(v.z)*sun.z);
  float lit=(reflected+.15*multi)*phaseFunction*side;
  float diffuse=.002+.088*(.4+.6*sqrt(min(1.,s/.4)))*properties.r*(1.-obs.x);
  float farSide=(phaseFunction*through+multi*diffuse)*(1.-side);
  float scattering=lit+farSide;
  if(sampleLayer==10)scattering=lit;
  if(sampleLayer==16)scattering=farSide;
  vec3 direct=ice*scattering*vis;
  // Single exchange with a partly illuminated oblate disk. Compact fit
  // to solid-angle quadrature. Material and phase stay separate.
  float p=dot(sun,q)/r;
  float b=dot(v,q)/r;
  float g=.0916*pow(max(0.,(p+.157)/1.157),1.07)/pow(r,2.98)*(1.-.711*b);
  g*=(1.+.807*sun.z*sign(v.z)*(r-1.))*(1.-.374*s)/(1.+m);
  vec3 returned=g*(1.-obs.x)*ice*vec3(1.10,1.,.78)*(1.+1.29*pow(properties.r,1.91));
  if(sampleLayer==10||sampleLayer==15||sampleLayer==16)returned=vec3(0.);
  if(sampleLayer==14)direct=vec3(0.);
  if(sampleLayer==11)return vec4(vec3(obs.x),1.);
  if(sampleLayer==13)return vec4(vec3(vis),1.);
  // Collapse the zero-thickness sheet continuously at subpixel openings.
  float weight=wedge.z*min(1.,70500./max(1.,span));
  float alpha=(1.-obs.x)*weight;
  if(alpha<=0.)discard;
  vec3 color=(direct+returned)*weight;
  if((sampleLayer==0||sampleLayer==15)&&dot(q,v)<0.) {
    vec4 path=limb(q,v);
    color=color*(1.-path.a)+alpha*path.rgb;
  }
  return vec4(color,alpha);
}
#else
float illumination(vec3 p) {
  float z=sun.z<0.?min(-1.e-6,sun.z):max(1.e-6,sun.z);
  float t=clamp(-p.z/z,-5.,5.);
  vec2 q=p.xy+t*sun.xy;
  float r=length(q);
  vec2 radial=q/max(r,.00001);
  // Jacobian of the plane intersection projected along the radial normal.
  float projected=dot(radial,sun.xy)/z;
  float solarWidth=abs(t)*solarRadius*sqrt(1.+projected*projected);
  float width=equatorKm*length(vec2(.85*pixelSpan(r),1.68*solarWidth));
  float km=r*equatorKm;
  if(!hasTable || t<=0. || t>4. || km<66500. || km>141500.)return 1.;
  float T=slant(footprint(km,width),abs(z)).x;
  return mix(1.,T,smoothstep(0.,solarRadius,abs(z)));
}

vec3 clouds(vec3 v) {
  vec3 p=local/length(stretch(local));
  vec3 n=normalize(stretch(stretch(p)));
  vec3 pigment=loaded?texture2D(cloudColor,weather).rgb*scaleColor:fallback;
  vec3 field=loaded?texture2D(fields,weather).rgb:vec3(.5);
  float mu=clamp(dot(n,v),0.,1.);
  float s=dot(n,sun);
  float day=max(0.,s)+.006*pow(max(0.,1.-abs(s)/.024),2.);
  float path=inversesqrt(mu*mu+.015)+inversesqrt(s*s+.015);
  float haze=1.-exp(-.066*(1.+.4*(field.g-.5))*max(0.,path-2.1));
  float gray=dot(pigment,vec3(.2126,.7152,.0722));
  float phase=dot(v,sun);
  float zenith=pow(day,.83-.08*(field.r-.5)+.04*(field.b-.5));
  float beamLight=zenith*pow(.1+.9*mu,.158)*(.84+.16*max(phase,0.));
  // Pioneer 11 Barkstrom law, Dones et al., as tabulated by Dyudina
  // et al. 2016 (Eq. 4, Table 3). Use the red channel as an angular
  // shape for the bright limb and compare to ISS green separately.
  float angle=degrees(acos(clamp(phase,-1.,1.)));
  float high=clamp((angle-120.)/30.,0.,1.6);
  float A=1.34+.03*clamp((angle-90.)/30.,0.,1.)+.86*high;
  float B=1.46-.10*clamp((angle-60.)/60.,0.,1.)-.02*high;
  float m=max(.015,mu);
  float crescent=A*pow(m*day/(m+day),B)/(.64*m);
  beamLight=mix(beamLight,crescent,.94*smoothstep(50.,120.,angle));
  float trans=illumination(p);
  if(sampleLayer==8)trans=1.;
  // Ring solid angle vanishes at the equator and pole. The planet
  // eclipses the largest share near local midnight.
  float u=abs(p.z),opening=abs(sun.z);
  float azimuth=clamp(dot(p.xy,sun.xy)/max(.00001,length(p.xy)*length(sun.xy)),-1.,1.);
  bool same=p.z*sun.z>0.;
  float peak=opening*(same?.0897:.0186);
  float belt=(1.-exp(-u/(.00829+.754*opening)))*pow(max(0.,1.-pow(u/.815,3.)),2.)*exp(-2.3*u);
  float arc=mix(.0793+1.31*opening*opening,1.,smoothstep(0.,.562-.358*opening,1.+azimuth));
  float returned=hasTable?peak*belt*arc*(1.-.616*azimuth):0.;
  if(sampleLayer==8||sampleLayer==15)returned=0.;
  if(sampleLayer==14)beamLight=0.;
  vec3 separation=vec3(.065+.045*(field.b-.5));
  vec3 deep=pigment-field.r*separation;
  vec3 upper=deep+separation;
  float coverage=1.-pow(1.-field.r,1.+.035*(path-2.));
  vec3 deck=mix(deep,upper,coverage);
  vec3 scatter=gray*vec3(.82,.96,1.16)*haze;
  vec3 base=deck*(1.-haze);
  if(sampleLayer==1)base=deep;
  if(sampleLayer==2)base=upper*coverage;
  if(sampleLayer==3)base=vec3(0.);
  if(sampleLayer==4)base=deck;
  if(sampleLayer==1||sampleLayer==2||sampleLayer==4)scatter=vec3(0.);
  if(sampleLayer==5)return pigment;
  if(sampleLayer==6)return vec3(field.r);
  if(sampleLayer==7)return vec3(field.g);
  if(sampleLayer==12)return vec3(trans);
  // Finite slant column reddens the thinning deck less than a hard
  // opaque limb. Forward haze remains visible at high phase.
  float grazing=exp(-mu*mu/.0095);
  float forward=smoothstep(105.,150.,angle);
  beamLight*=1.-.12*grazing;
  vec3 color=base*(beamLight*trans+returned)+scatter*(beamLight*mix(.024,1.,trans)+returned);
  // Short wavelengths preferentially survive in the path light of a
  // shaded winter limb. The reference pigment itself stays at the OPAL epoch.
  float cool=.75*smoothstep(.018,.132,-p.z*sun.z)*(1.-smoothstep(.03,.58,min(mu,max(s,0.))));
  if(sampleLayer!=4)color=mix(color,dot(color,vec3(.2126,.7152,.0722))*vec3(.58,.86,1.45),cool);
  // The forward lobe forms above the absorbing pigments of the polar
  // deck. WAC GRN limb transects favor a weaker dependence at high phase.
  float aerosol=mix(gray,.64,.86*forward);
  if(sampleLayer==0||sampleLayer>=8)color=mix(color,aerosol*vec3(1.14,1.02,.72)*(beamLight*trans+returned),.74*forward);
  return color;
}
#endif

void main(){
  #include <logdepthbuf_fragment>
  vec3 v=normalize(eye-local);
  #ifdef RING_PLANE
    gl_FragColor=ring(local,v);
  #elif defined(LIMB)
    gl_FragColor=limb(stretch(local),v);
    if(gl_FragColor.a<=0.)discard;
  #else
    gl_FragColor=vec4(clouds(v),1.);
  #endif
  gl_FragColor.rgb*=energy*(calibrated?1.:1.185);
  #include <colorspace_fragment>
}
