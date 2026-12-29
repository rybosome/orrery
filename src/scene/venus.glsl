// Venus in IAU_VENUS. Unit distance = 6,121.8 km. All fields are linear.
#include <common>
#include <logdepthbuf_pars_fragment>
varying vec3 local;
uniform vec3 eye, sun;
uniform vec4 wind;
uniform float energy, solarRadius, phaseDeg, phaseGain;
uniform bool loaded, calibrated;
uniform int sampleLayer;
uniform sampler2D weather, optical;
const float km=1./6121.8;
const vec3 cream=vec3(.981,.944,.838);

vec2 flowUV(vec3 p,bool lower) {
  float latitude=asin(clamp(p.z,-1.,1.));
  float shear=min(.53,.48*p.z*p.z+.11*max(0.,-p.z));
  float drift=wind.z*shear*(lower?.833:1.);
  // Longitude increases east. To see westward motion, trace a point east.
  float lon=atan(p.y,p.x)+drift;
  float lat=latitude-wind.w*(.28*sin(3.*latitude)-.04)*cos(latitude);
  return vec2(lon/(2.*PI)+(lower?wind.y:wind.x),.5+lat/PI);
}

// Never differentiate a wrapped longitude. Clamp only the vertical coordinate.
vec3 field(sampler2D data,vec2 uv) {
  vec2 dx=dFdx(uv),dy=dFdy(uv);
  dx.x-=floor(dx.x+.5);
  dy.x-=floor(dy.x+.5);
  return textureGrad(data,uv,dx,dy).rgb;
}

// Intersection with the lower reflecting level and its solar path back
// through the upper one. Cloud color contains no illumination or terrain.
vec3 clouds(vec3 p,vec3 ray,float mu,float u,float slant) {
  if(!loaded) return cream;
  float h=9.*km;
  float lowerMu=sqrt(max(0.,mu*mu-h*(2.-h)));
  vec3 under=p+ray*(h*(2.-h)/max(.054,mu+lowerMu));
  float us=max(0.,dot(under,sun));
  vec3 castPoint=under+sun*(sqrt(us*us+h*(2.-h))-us);
  vec2 uv=flowUV(p,false);
  vec3 pigment=field(weather,uv)*1.6;
  vec3 properties=(field(optical,uv)-.5)/.8;
  float lower=(field(optical,flowUV(normalize(under),true)).b-.5)/.8;
  float veil=(field(optical,flowUV(normalize(castPoint),false)).g-.5)/.8;
  float overlap=smoothstep(.045,.105,mu)*smoothstep(-.05,.08,u);
  float shadow=.24*(properties.r-veil);
  float calm=exp(-.045*(slant-2.));
  vec3 color=cream+calm*(pigment-cream+overlap*(.15*lower+shadow));
  if(sampleLayer==1)color=cream+lower;
  if(sampleLayer==2)color=pigment;
  if(sampleLayer==5)return pigment;
  if(sampleLayer==6)return vec3(.5+properties.r);
  if(sampleLayer==7)return vec3(.5+properties.g);
  return max(color,vec3(.14));
}

// Bounded path through a curved, exponentially stratified upper haze.
// A resolved tangent sees both halves of the column. On the disk only
// the near column is visible. Integrate over the edge pixel footprint.
void main(){
  #include <logdepthbuf_fragment>
  vec3 ray=normalize(local-eye);
  vec3 impact=local-ray*dot(local,ray);
  float b=length(impact);
  float width=max(.000001,length(vec2(dFdx(b),dFdy(b))));
  float height=b-1.;
  float disk=clamp(.5-height/width,0.,1.);
  float mu=sqrt(clamp(1.-b*b,0.,1.));
  vec3 p=normalize(impact-ray*mu);
  float u=dot(p,sun);
  float path=inversesqrt(.0012+.9988*mu*mu);
  float beam=inversesqrt(.0012+.9988*max(0.,u)*max(0.,u));
  vec3 color=clouds(p,ray,mu,u,path+beam);
  if(height>max(.5*width,35.*km) || dot(eye,ray)>=0.)discard;

  float ph=smoothstep(65.,160.,phaseDeg);
  float soft=.030+.018*smoothstep(65.,135.,phaseDeg);
  // Finite solar disk integrated in quadrature with diffuse twilight.
  soft=length(vec2(soft,.5*solarRadius));
  float day=u>.35?u:soft*log(1.+exp(min(16.,u/soft)));
  float sky=(u>.045?u:.045*exp(min(0.,(u-.045)/.045)))*smoothstep(-.17,-.075,u);
  float tau=.041+.022*ph;
  float haze=(1.-exp(-tau*path))*(.47+.53*ph);
  float high=(.66*pow(sky,.60)+.34*sky/(sky+mu+.046))*(.86+.14*sqrt(mu));
  float diffuse=pow(day,.77)*(.78+.22*sqrt(mu))/(.87+.13*mu);
  float direct=day/(day+mu+.048);
  float weight=.60*ph;
  float taper=pow((mu+.105)/1.105,.255*(1.-ph))*(1.-.60*ph*exp(-5.5*mu));
  float grazing=pow(max(1.e-8,1.-exp(-day/.202)),.736*smoothstep(75.,130.,phaseDeg));
  float light=mix(diffuse,direct,weight);
  if(sampleLayer==14)light=(1.-weight)*diffuse;
  if(sampleLayer==15)light=weight*direct;
  if(sampleLayer==4)haze=0.;
  vec3 air=vec3(.967,.993,1.04);
  vec3 deck=color*light*(1.-haze);
  vec3 mist=air*high*haze;
  if(sampleLayer==3)deck=vec3(0.);
  if(sampleLayer==14||sampleLayer==15)mist=vec3(0.);
  // Average the exterior radial column over the portion outside the disk.
  float lo=max(0.,height-.5*width), hi=max(lo,height+.5*width);
  float column=exp(-lo/(4.3*km));
  float stepH=(hi-lo)/(4.3*km);
  if(stepH>.001)column*=(1.-exp(-stepH))/stepH;
  float tangent=1.-exp(-tau*column*sqrt(2.*PI/(4.3*km)));
  float alpha=disk+(1.-disk)*tangent;
  vec3 result=disk*(deck+mist)+(1.-disk)*tangent*air*high;
  result*=phaseGain*taper*grazing;
  // The upper layer remains sunlit beyond the terminator. Average the
  // sharply peaked source over a radial pixel before display compression.
  // The finite solar cone and geometric horizon taper the two tips.
  if(phaseDeg>150. && height>-.055-width && (sampleLayer==0||sampleLayer==3)){
    float strength=.145*smoothstep(150.,177.,phaseDeg)
      +smoothstep(160.,170.,phaseDeg)*(4.12-1.64*smoothstep(174.,179.,phaseDeg));
    float incoming=dot(impact,sun)/max(.01,b);
    float rayCos=dot(ray,sun);
    float arc=0.;
    for(int j=0;j<8;++j){
      float z=height+width*((float(j)+.5)/8.-.5);
      float cosine=sqrt(max(0.,-z*(2.+z)));
      float sunCos=incoming*(1.+min(0.,z))-rayCos*cosine;
      float horizon=sqrt(2.*(max(z,0.)+4.3*km));
      float lit=smoothstep(-horizon-solarRadius,solarRadius+.005,sunCos);
      float density=z<=0.?1.:1.-exp(-tau*sqrt(2.*PI/(4.3*km))*exp(-z/(4.3*km)));
      arc+=exp(-cosine*cosine/.006)*lit*density;
    }
    result+=air*(strength*arc/8.);
  }
  result*=energy;
  if(sampleLayer>=5&&sampleLayer<=7)result=color*disk;
  if(sampleLayer==11)result=vec3(1.-disk)*(1.-tangent);
  if(sampleLayer==12)result=vec3(exp(-tau*beam))*disk;
  if(!calibrated){
    vec3 excess=max(vec3(0.),result-.81);
    result=min(result,vec3(.81))+.183*excess/(.183+excess);
  }
  gl_FragColor=vec4(result,alpha);
  #include <colorspace_fragment>
}
