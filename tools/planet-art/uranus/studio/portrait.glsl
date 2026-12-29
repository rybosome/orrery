// U02. Material sketch in the test browser only. East-positive graphic coordinates.
// Iris set from published near-opposition display ratios. No spacecraft imagery sampled.
float uBell(float x,float sigma){float t=x/sigma;return exp(-.5*t*t);}
float uHash(vec2 p){
  vec3 v=fract(vec3(p.xyx)*vec3(.1031,.1030,.0973));
  v+=dot(v,v.yzx+33.33);
  return fract((v.x+v.y)*v.z)*2.-1.;
}
float uNoise(vec2 p){
  vec2 i=floor(p),f=fract(p); f=f*f*(3.-2.*f);
  return mix(mix(uHash(i),uHash(i+vec2(1,0)),f.x),mix(uHash(i+vec2(0,1)),uHash(i+vec2(1)),f.x),f.y);
}
float uFold(vec2 p){
  return .55*uNoise(p)+.29*uNoise(p*2.21+8.4)+.145*uNoise(p*4.69+17.7)+.083*uNoise(p*9.87);
}
float uDelta(float e,float center){return mod(e-center+180.,360.)-180.;}
float uPlume(float lon,float lat,vec2 center,vec2 size,float angle,float seed){
 vec2 p=vec2(uDelta(lon,center.x),lat-center.y)/size;
 float h=uFold(p*vec2(2.2,3.7)+seed);
 p.y+=p.x*angle+.12*sin(p.x*2.8+seed)+.32*h;
 p.x+=.21*h+.23*sin(p.y*3.);
 float core=exp(-dot(p,p)*.65);
 float whorl=.65*exp(-dot((p-vec2(1.,.32))*vec2(1.7,2.8),(p-vec2(1.,.32))*vec2(1.7,2.8)));
 float tail=.31*uBell(p.x+1.2,1.8)*uBell(p.y-.32*sin(p.x),.3);
 return max(0.,(core+whorl+tail)*(.92+.7*h));
}
vec3 uPortrait(vec2 uv,vec3 normalU,vec3 eyeU,vec3 lightU) {
 float lon=360.*(uv.x-.5), lat=180.*(uv.y-.5);
 float a=radians(lon), b=radians(lat), pole=cos(b);
 vec2 p=vec2(lon,lat);
 // The periodic curve carries low-amplitude streaks along latitude. No projected lighting in the pattern.
 float wave=(.38*sin(3.*a+lat*.22)+.25*cos(7.*a-1.+lat*.05)+.15*sin(13.*a+2.))*pole;
 vec2 o=vec2(cos(a),sin(a))*pole;
 vec2 j=vec2(14.*o.x+7.*o.y,lat*.94+.38*wave);
 float base=uFold(vec2(o.y*6.,lat*.36+o.x*.2));
 float w=uFold(j+vec2(.9*base,.42*base+.2*sin(2.3*lat)));
 float w2=uFold(vec2(o.y*39.-o.x*19.+base*1.5,lat*3.7+w*1.1+wave));
 float v=lat+wave*.76+pole*(base*.48+w*.19);
 float fine=pole*(.44*base+.41*w+.3*w2);
 vec3 c=vec3(.618,.874,1.);
 float detail=.006*base, cloud=0.;
 #if UINDEX==0
 // Voyager. Copper-colored false-color residual is specifically excluded.
 float south=smoothstep(8.,68.,-v);
 c+=vec3(.125,.067,-.009)*south;
 c+=vec3(.024,.013,.001)*uBell(v+46.,6.)-vec3(.012,.006,.002)*uBell(v+82.,11.);
 detail+=.003*fine+.003*uBell(v+28.,2.5);
 #elif UINDEX==1
 // Equinox. The receding south stays ahead of the emerging north.
 c+=vec3(.054,.024,-.002)*smoothstep(25.,48.,-v)+vec3(.017,.008,0.)*smoothstep(30.,56.,v);
 c+=vec3(.049,.021,.004)*uBell(v+45.1,3.25)+vec3(.023,.011,.003)*uBell(v-45.,3.);
 c-=vec3(.018,.011,.003)*(uBell(v+36.6,3.8)+.72*uBell(v-33.3,5.2));
 detail+=.007*fine+.004*uBell(v-3.,6.4)-.005*uBell(v+20.,2.1)+.003*uBell(v+14.,1.5);
 cloud=.59*uPlume(lon,lat,vec2(333.,-27.),vec2(3.8,1.34),-.19,4.)+.36*uPlume(lon,lat,vec2(17.,31.),vec2(2.3,1.09),.22,1.);
 #elif UINDEX==2
 // Nov 2022, OPAL B. Smooth fits to relative, per-filter row medians.
 float cap=.28*smoothstep(5.,44.,v)+.56*smoothstep(32.5,57.5,v)+.16*smoothstep(43.,68.,v);
 c+=vec3(.159,.071,-.009)*cap;
 c+=vec3(.014,.008,.001)*uBell(v-30.8,3.8)-vec3(.013,.006,.002)*uBell(v-36.8,2.);
 c+=vec3(.018,.016,.013)*uBell(v-47.8,1.15);
 c+=vec3(.036,.018,-.002)*smoothstep(20.,67.,-v);
 float fold=uFold(vec2(6.*o.x+35.*o.y+w,lat*6.+base+w+wave));
 detail+=.014*fine+.016*uBell(v-45.,8.)*(w+.9*w2+.55*fold)+.006*uBell(v-24.,2.8)-.005*uBell(v-12.,6.);
 // Positions measured, patches illustrated. No 117E IR-only companion.
 cloud=uPlume(lon,lat,vec2(188.,34.),vec2(2.65,1.17),.12,8.)
 +.65*uPlume(lon,lat,vec2(164.,41.5),vec2(2.26,1.12),-.23,1.4);
 #else
 // Neptune is a standalone palette control, not a proposed weather design.
 c=vec3(.554,.805,1.)+vec3(.018,.011,.003)*smoothstep(28.,68.,abs(v));
 detail+=.006*fine-.012*uBell(v+24.,6.2)+.01*uBell(v+43.,3.);
 #endif
 // Study contrast in translated light. Apply the same chroma operation to both worlds.
 float tr=smoothstep(.005,.20,1.-dot(normalize(lightU),vec3(0.,0.,1.)));
 c=mix(vec3(dot(c,vec3(.2126,.7152,.0722))),c,1.+.145*tr);
 #if UINDEX==2
 c+=tr*vec3(.049,.024,.005)*(cap-.54);
 detail+=tr*(.019*uBell(v-48.,2.9)-.022*uBell(v-37.,2.4)+.009*uBell(v-29.,2.1)-.008*uBell(v-16.,4.));
 // C22b. One local contrast adjustment centered at 45 N, using the original haze contour.
 float tEdge=clamp((v-45.)/12.5,-1.,1.);
 float gateEdge=1.-tEdge*tEdge;
 detail+=.036*4.20136*tEdge*gateEdge*gateEdge*gateEdge;
 #endif
 float mu=clamp(dot(normalU,eyeU),0.,1.);
 float d=dot(normalU,lightU);
 float sun=max(d,0.)+.010*pow(max(0.,1.-abs(d)/.04),2.);
 // Regularized Minnaert-like colored scattering. The broadband G and B
 // differ by less than the OPAL narrow passbands. Edge path suppresses texture.
 float path=inversesqrt(.0025+.9975*mu*mu)+inversesqrt(.0025+.9975*sun*sun);
 float weight=exp(-.045*(path-2.));
 vec3 tex=c*(1.+detail*weight)+vec3(.117,.060,.024)*cloud*weight;
 vec3 haze=mix(tex,vec3(.61,.823,.938),.56*(1.-weight));
 vec3 k=vec3(.755,.801,.839);
 vec3 incidence=pow(vec3(sun),k)*pow(vec3(max(mu,.12)),k-1.);
 // Dampen the grazing-angle upturn away from opposition.
 incidence*=pow(vec3(max(mu,.12)),(1.-k)*tr*.94);
 float grazing=1.-.73*exp(-pow(mu/(.142+.11*tr),1.6));
 vec3 y=(.927-.088*tr)*haze*incidence*grazing;
 y+=vec3(.0002,.00052,.00078)*smoothstep(-.1,0.,d);
 // Invert nominal 1.5 Narkowicz before the normal Sol output pass.
 vec3 h=max(y-.82,0.); y=min(y,vec3(.82))+.098*h/(.098+h);
 vec3 A=2.51-2.43*y,B=.03-.59*y;
 return (sqrt(B*B+.56*A*y)-B)/(3.*A);
}
