// Two emitting decks with explicit incident and observer intersections.
// All geometry is in body radii. No latitude or longitude controls the light.
#include <common>
#include <logdepthbuf_pars_fragment>
varying vec3 wetN,wetV,wetL;
uniform sampler2D wetAlbedo,wetNormal,wetRough,wetWater;
uniform sampler2D lowField,highField,lowSlope,highSlope;
uniform vec3 diffuse,wetStar,wetTint;
uniform float wetEnergy,wetRadius,wetStarRadius;
uniform int wetLevel,wetMode,wetInset;
uniform sampler2D straitAlbedo,straitNormal,straitWater,straitHigh,straitSlope,straitLow;
uniform bool wetRaw;

vec2 coordinates(vec3 p){
 return vec2(.5+atan(p.y,p.x)/(2.*PI),.5+asin(clamp(p.z,-1.,1.))/PI);
}
vec3 east(vec3 p){return normalize(vec3(-p.y,p.x,0.)+vec3(0.,1.e-8,0.));}
vec3 bumped(vec3 p,vec3 data,float factor){
 vec3 e=east(p);
 vec3 n=2.*data-1.;
 return normalize(n.z*p+factor*(n.x*e+n.y*cross(p,e)));
}
vec2 grad(vec3 p,vec3 d){
 vec3 e=east(p);
 return vec2(dot(e,d)/max(length(p.xy),.0001)*.5,dot(cross(p,e),d))/PI;
}
// Numerically stable distance from a shell to a slightly higher one.
vec3 through(vec3 p,vec3 dir,float dh){
 float c=max(0.,dot(p,dir));
 float s=dh/wetRadius;
 return normalize(p+dir*(s*(2.+s)/(sqrt(c*c+s*(2.+s))+c+.0000001)));
}
float slant(float mu){
 return inversesqrt(.0025+.9975*mu*mu);
}
// 3,050 km gnomonic survey at 44.85 W, 8.7 S. East, north and radial basis.
const mat3 surveyFrame=mat3(vec3(0.7052531589,0.7089555571,0.0000000000),vec3(0.1072371991,-0.1066771713,0.9884938868),vec3(0.7007982342,-0.6971384362,-0.1512608202));
vec2 surveyed(vec3 p){
 vec3 w=p*surveyFrame;
 return .5+w.xy*wetRadius/(3050.*max(.1,w.z));
}
vec2 localDx,localDy;
float weight(vec3 p){
 if(dot(p,surveyFrame[2])<.91)return 0.;
 vec2 edge=abs(surveyed(p)-.5);
 float x=clamp((max(edge.x,edge.y)-.385)/.11,0.,1.);
 float pitch=3050.*min(length(localDx),length(localDy));
 return (1.-x*x*x*(10.+x*(6.*x-15.)))*(1.-smoothstep(4.,9.,pitch));
}
vec3 atlas(sampler2D globalMap,sampler2D insetMap,vec3 p,vec2 dx,vec2 dy,float f){
 vec3 value=textureGrad(globalMap,coordinates(p),dx,dy).rgb;
 if(f>0.)value=mix(value,textureGrad(insetMap,surveyed(p),localDx,localDy).rgb,f);
 return value;
}
vec3 cloudField(sampler2D data,vec3 q,vec2 dx,vec2 dy,bool high){
 if(!high)return atlas(data,straitLow,q,dx,dy,wetInset>=6?weight(q):0.);
 return atlas(data,straitHigh,q,dx,dy,wetInset>=5?weight(q):0.);
}
struct Cloud{vec3 p;float a;float h;float b;};
Cloud deck(sampler2D data,vec3 p,vec3 dir,vec2 range,float origin,vec2 dx,vec2 dy){
 vec3 q=through(p,dir,range.x+.5*range.y-origin);
 float h=range.x+range.y*cloudField(data,q,dx,dy,range.x>4.).g;
 q=through(p,dir,h-origin);
 vec3 v=cloudField(data,q,dx,dy,range.x>4.);
 float a=1.-pow(max(0.,1.-v.r),min(3.,1.+.20*(slant(max(dot(q,dir),0.))-1.)));
 // Soften the first opacity codes where sparse ice crystals fade into dark water.
 a*=.10+.90*smoothstep(0.,.09,a);
 return Cloud(q,a,h,v.b);
}
vec3 litCloud(Cloud c,sampler2D relief,vec3 L,vec2 dx,vec2 dy){
 vec3 n=bumped(c.p,atlas(relief,straitSlope,c.p,dx,dy,wetInset>=5&&c.h>4.?weight(c.p):0.),1.12);
 float s=dot(c.p,L), terminator=sqrt(2.*c.h/wetRadius);
 float day=smoothstep(-terminator-wetStarRadius,.07,s);
 float direct=max(0.,dot(n,L));
 float energy=(.24+.79*direct)*day*(.5+.5*pow(max(s,0.),.4));
 return mix(vec3(.325,.385,.49),vec3(1.,.907,.832),c.b)*energy;
}
// The same inverse of the default Orrery display curve as giantClouds.glsl.
vec3 cameraInput(vec3 y){
 vec3 h=max(y-.83,0.);
 y=clamp(y,0.,.83)+.16*h/(.16+h);
 vec3 a=2.51-2.43*y,b=.03-.59*y;
 return (sqrt(b*b+.56*a*y)-b)/(3.*a);
}
void main(){
 #include <logdepthbuf_fragment>
 vec3 N=normalize(wetN),V=normalize(wetV),L=normalize(wetL);
 float s=dot(N,L),mu=max(dot(N,V),0.),sun=max(s,0.);
 float day=smoothstep(-wetStarRadius,wetStarRadius,s);
 vec2 uv=coordinates(N),dx=grad(N,dFdx(N)),dy=grad(N,dFdy(N));
 localDx=dFdx(surveyed(N));localDy=dFdy(surveyed(N));
 float f=wetInset>=3?weight(N):0.;
 vec3 result=diffuse*sun;
 if(wetLevel>0){
   vec3 base=atlas(wetAlbedo,straitAlbedo,N,dx,dy,f);
   vec3 n=bumped(N,atlas(wetNormal,straitNormal,N,dx,dy,f),1.4);
   float rough=textureGrad(wetRough,uv,dx,dy).r;
   float water=atlas(wetWater,straitWater,N,dx,dy,f).r;
   vec2 upper=vec2(5.,10.),lower=vec2(.5,3.5);
   Cloud top=deck(highField,N,V,upper,0.,dx,dy);
   Cloud low=deck(lowField,N,V,lower,0.,dx,dy);
   Cloud sunTop=deck(highField,N,L,upper,0.,dx,dy);
   Cloud sunLow=deck(lowField,N,L,lower,0.,dx,dy);
   Cloud alternate=deck(highField,low.p,L,upper,low.h,dx,dy);
   if(wetMode==1||wetMode==5){top.a=0.;low.a=0.;sunTop.a=0.;sunLow.a=0.;alternate.a=0.;}
   if(wetMode==6){low.a=0.;sunLow.a=0.;}
   if(wetMode==7){top.a=0.;sunTop.a=0.;alternate.a=0.;}
   if(wetMode==4){sunTop.a=0.;sunLow.a=0.;alternate.a=0.;}
   float transmission=(1.-sunTop.a)*(1.-sunLow.a);
   float shade=day*(.9*max(dot(n,L),0.)+.1*sun);
   vec3 ground=base*(shade*(.16+.84*transmission)+.035*smoothstep(-.065,.15,s));
   // One bounded Beckmann lobe. Sum mean square slope and angular variance
   // of a uniform stellar disk in half-vector space. No second PBR highlight.
   vec3 H=normalize(L+V+vec3(.00000001));
   float m=clamp(dot(H,N),.0001,1.);
   float variance=pow(clamp(rough*.43,.044,.096),2.)+.125*wetStarRadius*wetStarRadius;
   float distribution=exp((m*m-1.)/(variance*m*m))/(variance*m*m*m*m);
   float fresnel=.0204+.9796*pow(1.-clamp(dot(H,L),0.,1.),5.);
   float glint=.28*water*day*transmission*fresnel*distribution/(4.*max(mu,.12))*smoothstep(0.,.11,mu);
   if(wetMode==2||wetMode==5)glint=0.;
   vec3 ocean=base*(.32+.68*sun)*(.43+.57*transmission)*smoothstep(-.08,.18,s);
   result=mix(ground,ocean,water)+vec3(glint);
   result=mix(result,litCloud(low,lowSlope,L,dx,dy)*(1.-.74*alternate.a),low.a);
   result=mix(result,litCloud(top,highSlope,L,dx,dy),top.a);
   // A finite slant column attenuates the surface and adds in-scattered light.
   if(wetMode!=3){
     float haze=1.-.75*top.a-.18*(1.-top.a)*low.a;
     float path=(slant(mu)+.44*slant(sun))*haze;
     vec3 air=exp(-vec3(.017,.030,.048)*path);
     float scatter=smoothstep(-.078,.18,s)*(.35+.65*sqrt(sun));
     vec3 sky=vec3(.22,.29,.42)*(1.+.42*max(-dot(L,V),0.));
     result=result*air+sky*(1.-air)*scatter*(.26+.74*pow(1.-mu,1.6));
   }
   if(wetMode==8)result=vec3(glint*(1.-top.a)*(1.-low.a));
   if(wetMode==9)result=vec3(transmission,(1.-top.a)*(1.-low.a),water);
   if(wetMode==10)result=base;
   if(wetMode==11)result=vec3(water);
 }
 if(wetMode<9)result*=wetStar*wetTint*wetEnergy;
 if(!wetRaw)result=cameraInput(result);
 gl_FragColor=vec4(result,1.);
 #include <colorspace_fragment>
}
