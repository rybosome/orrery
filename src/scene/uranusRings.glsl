// M. IAU_URANUS, km. Voyager PPS 23 and 94 km profiles, each binned
// from the inside out and normalized independently before interpolation.
uniform vec3 uLight, uObserver, uSupport;
uniform vec2 uApse;
uniform float uSolar;
uniform bool uShadows;
varying vec3 ringLocal;
const vec2 depths[32]=vec2[32](
  vec2(0.1471046,1.7626940), vec2(0.4599846,1.2600910), vec2(0.6451512,1.1969046),
  vec2(0.5876573,1.0045438), vec2(0.8216568,0.7993710), vec2(0.9479602,0.7594041),
  vec2(1.0480490,0.7097703), vec2(1.0466492,0.8972729), vec2(1.0557353,0.5598593),
  vec2(1.0304980,0.9097041), vec2(0.9452624,0.6984896), vec2(0.8282894,0.6135899),
  vec2(0.8979514,0.6212125), vec2(0.9871116,0.7298324), vec2(0.9243646,0.6532671),
  vec2(0.8542418,0.4142272), vec2(0.8965542,0.8080737), vec2(1.0633909,0.6561515),
  vec2(1.0556411,0.9005669), vec2(1.1935909,1.3179226), vec2(1.3626776,1.5188910),
  vec2(1.6423847,0.8835009), vec2(2.4806788,1.4975378), vec2(2.4169748,1.6954687),
  vec2(1.7427764,1.8687441), vec2(0.9934871,1.1850859), vec2(1.0709295,1.0199669),
  vec2(1.0848665,0.7837575), vec2(0.7436595,1.0039851), vec2(0.5390177,0.9518353),
  vec2(0.3475545,0.9720132), vec2(0.1381483,1.3462653)
);
float span(float r){return length(vec2(dFdx(r),dFdy(r)));}
float integral(float x){
  x=clamp(x,-4.,4.);
  return 1./(1.+exp(-1.59576912*x*(1.+.044715*x*x)));
}
// Analytic footprint, including very small differences of nearly equal CDFs.
float cover(float dr,float width,float sigma){
  if(abs(dr)>.5*width+4.*sigma)return 0.;
  float w=width/sigma,x=dr/sigma;
  if(w<.015)return .39894228*w*exp(-.5*x*x);
  return integral(x+.5*w)-integral(x-.5*w);
}
vec2 strand(float dr,float w,float tau,float sigma,float m,float s,float face,float q){
  float area=cover(dr,w,sigma);
  if(area<=0.)return vec2(0.);
  float t=exp(-tau/m);
#ifdef RECEIVER
  return vec2(area*(1.-t),0.);
#else
  // Integrate each optical path before summing the subpixel contributions.
  float reflected=s/(m+s)*(1.-exp(-tau*(1./m+1./s)));
  float through=abs(m-s)<.002*(m+s)?t*tau/m:s*(t-exp(-tau/s))/(m-s);
  return vec2(area*(1.-t),area*q*mix(max(0.,through),reflected,face));
#endif
}
float midline(float cf){
  const float e=405.894/51149.279;
  return 51149.279*(1.-e*e)/(1.+e*cf);
}
vec2 profile(vec2 p,float extra,float m,float s,float face,float phase){
  float r=length(p);
  float cf=dot(p/max(1.,r),uApse);
  float d=r-midline(cf), w=58.574-38.712*cf;
  float sigma=length(vec2(.40*span(r),extra))+.0001;
  float epsSigma=length(vec2(.40*span(d),extra))+.0001;
  if(r<41837.-4.*sigma || r>51604.+4.*max(sigma,epsSigma))return vec2(0.);
  // Visible phase law strongest near opposition. Artistic display gains
  // apply only to scattering. Lambda alone gets a provisional forward term.
  float q=.050*pow(10.,-.4*(.030*phase+.5*phase/(8.+phase)));
  float inner=5.825*q;
  vec2 sum=vec2(0.);
  if(abs(d)<.5*w+4.*epsSigma){
    float f=smoothstep(23.,94.,w);
    for(int j=0;j<32;j++){
      float tau=(43./w)*mix(depths[j].x,depths[j].y,f);
      float delta=w*((float(j)+.5)/32.-.5);
      sum+=strand(d-delta,w/32.,tau,epsSigma,m,s,face,1.65*q);
    }
  }
  sum+=strand(r-41838.,1.53,0.3,sigma,m,s,face,inner);
  sum+=strand(r-42234.,2.28,0.5,sigma,m,s,face,inner);
  sum+=strand(r-42571.,2.33,0.3,sigma,m,s,face,inner);
  sum+=strand(r-44718.,8.46,0.4,sigma,m,s,face,inner);
  sum+=strand(r-45661.,9.49,0.3,sigma,m,s,face,inner);
  sum+=strand(r-47176.,1.6,0.4,sigma,m,s,face,inner);
  sum+=strand(r-47627.,2.15,0.3,sigma,m,s,face,inner);
  sum+=strand(r-48300.,4.6,0.5,sigma,m,s,face,inner);
  sum+=strand(r-50024.,2.3,0.1,sigma,m,s,face,inner+.095*pow(max(0.,-cos(radians(phase))),65.));
  return sum;
}
vec3 oblate(vec3 x){return x*vec3(1.,1.,25559./24973.);}
#ifdef RECEIVER
// At equinox, project the opaque grazing limit of the narrow ribbons onto
// height. A radial intersection divided by the Sun's z becomes singular here.
float edgeShadow(vec3 p){
  float sig=.4*span(p.z);
  if(abs(p.z)>80000.*(abs(uLight.z)+2.*uSolar)+4.*sig)return 0.;
  const vec2 bands[10]=vec2[10](vec2(41838.,1.53),vec2(42234.,2.28),vec2(42571.,2.33),vec2(44718.,8.46),vec2(45661.,9.49),vec2(47176.,1.6),vec2(47627.,2.15),vec2(48300.,4.6),vec2(50024.,2.3),vec2(51149.279,58.574));
  vec2 l=normalize(uLight.xy);
  float b=dot(p.xy,l),c=dot(p.xy,p.xy)-b*b;
  float total=0.;
  for(int i=0;i<10;i++){
    vec2 band=bands[i];
    float t=sqrt(band.x*band.x-c)-b;
    if(i==9){
      float cf=dot(normalize(p.xy+t*l),uApse);
      band=vec2(midline(cf),58.574-38.712*cf);
      t=sqrt(band.x*band.x-c)-b;
    }
    float pen=.5*t*uSolar;
    float sigma=length(vec2(sig,pen))+.0001;
    // Average |sin B| across the distribution of contributing solar rays.
    float z=abs(p.z+t*uLight.z);
    float slope=mix(abs(uLight.z),abs(p.z)/t,pen*pen/(sigma*sigma));
    float residual=.5*uSolar*sig/sigma;
    float width=band.y*length(vec2(slope,.798*residual))*band.x/(t+b);
    total+=cover(z,width,sigma);
  }
  return min(total,1.);
}
float castOnCloud(){
  vec3 p=ringLocal*25559./length(oblate(ringLocal));
  float z=uLight.z;
  if(abs(z)<=.002)return edgeShadow(p);
  float t=clamp(-p.z/z,-150000.,150000.);
  vec2 hit=p.xy+t*uLight.xy;
  float k=dot(hit/max(1.,length(hit)),uLight.xy)/z;
  // Project the uniform solar disk onto the radial normal. Its 1-D RMS
  // is half the projected radius. Convolve in quadrature with the pixel.
  float pen=.5*uSolar*abs(t)*sqrt(1.+k*k);
  vec2 v=profile(hit,pen,abs(z),abs(z),1.,0.);
  float a=t>0.&&t<85000.?clamp(v.x,0.,1.):0.;
  return abs(z)<.004?mix(edgeShadow(p),a,smoothstep(.002,.004,abs(z))):a;
}
#else
uniform float energy;
// Circular segment remaining above the oblate horizon. Match the variance
// of one reconstruction footprint when the solar disk is unresolved.
float visibility(vec3 p){
  vec3 l=oblate(uLight),q=oblate(p);
  float t=max(0.,-dot(q,l)/dot(l,l));
  vec3 v=q+t*l;
  float r=length(v),dist=r-25559.;
  float pen=t*uSolar*length(oblate(v/max(.001,r)));
  float x=dist/(length(vec2(pen,.8*span(dist)))+.0001);
  if(x<=-1.)return 0.;
  if(x>=1.)return 1.;
  return .5+(asin(x)+x*sqrt(1.-x*x))*.318309886;
}
void main(){
  #include <logdepthbuf_fragment>
  vec3 p=ringLocal*25362.;
  vec3 v=normalize(uObserver-p);
  float ph=degrees(acos(clamp(dot(uLight,v),-1.,1.)));
  float m=max(abs(v.z),.00001);
  float face=smoothstep(-uSolar,uSolar,sign(v.z)*uLight.z);
  // The mean absolute solar elevation tends to 4R/(3 pi) at equinox.
  float s=abs(uLight.z);
  if(s<uSolar){
    float t=s/uSolar,h=sqrt(max(0.,1.-t*t));
    s=uSolar*(2./(3.*PI))*((2.+t*t)*h+3.*t*asin(t));
  }
  float lit=visibility(p);
  vec2 rad=profile(p.xy,0.,m,s,face,ph)*uSupport.z;
  if(rad.x<=0.)discard;
  gl_FragColor=vec4(vec3(1.02,1.,.985)*rad.y*lit*energy,clamp(rad.x,0.,1.));
}
#endif
