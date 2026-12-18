// Continuous spherical terrain. No image input. The reference radius and all
// heights are in km. Sample locations are unit vectors, never planar noise UVs.
#include <algorithm>
#include <atomic>
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <vector>
#include <array>
#include <string>
#include <thread>
#include <filesystem>
#include <iostream>
#include <chrono>
#include "impacts.hpp"

using namespace std;
constexpr float PI = 3.141592654f, D = PI / 180, R = 5026, RAD = R * D;
inline float sqr(float x) { return x * x; }
inline float sat(float x) { return clamp(x, 0.f, 1.f); }
inline float mix(float a, float b, float h) { return a + h * (b - a); }
inline float cubic(float t) { return t * t * (3 - 2 * t); }
inline float smooth(float a, float b, float x) { return cubic(sat((x - a) / (b - a))); }
inline float gauss(float x) { return expf(-x * x); }
struct P {
    float x, y, z;
    P operator*(float s) const { return {x * s, y * s, z * s}; }
    P operator+(P p) const { return {x + p.x, y + p.y, z + p.z}; }
    P operator-(P p) const { return {x - p.x, y - p.y, z - p.z}; }
    float dot(P p) const { return x * p.x + y * p.y + z * p.z; }
    float len() const { return sqrtf(dot(*this)); }
    P unit() const { return (*this) * (1 / len()); }
};
inline P at(float a, float b) {
    return {cosf(a * D) * cosf(b * D), sinf(a * D) * cosf(b * D), sinf(b * D)};
}
inline P rotate(P p) {
    return {.8f * p.x - .48f * p.y + .36f * p.z, .6f * p.x + .64f * p.y - .48f * p.z,
            .6f * p.y + .8f * p.z};
}
// Cubic lattice. Rotating the basis between bands avoids a coherent grid.
inline float hash3(uint32_t k) {
    k ^= k >> 16;
    k *= 0x7feb352du;
    k ^= k >> 15;
    k *= 0x846ca68bu;
    k ^= k >> 16;
    return int32_t(k) * 4.656612873e-10f;
}
inline float noise(P p) {
    constexpr uint32_t X = 0x8da6b343u, Y = 0xd8163841u, Z = 0xcb1ab31fu;
    int i = floorf(p.x), j = floorf(p.y), k = floorf(p.z);
    float x = cubic(p.x - i), y = cubic(p.y - j), z = cubic(p.z - k);
    uint32_t h = i * X + j * Y + k * Z;
    auto section = [=](uint32_t a) {
        return mix(mix(hash3(a), hash3(a + X), x), mix(hash3(a + Y), hash3(a + Y + X), x), y);
    };
    return mix(section(h), section(h + Z), z);
}
inline float fb(P p, int n, float g = .52f) {
    float v = 0, a = 1;
    for (int i = 0; i < n; i++) {
        v += noise(p) * a;
        p = rotate(p) * 2.071f + P{1.19f, 5.73f, -7.27f};
        a *= g;
    }
    return v;
}
inline P field(P p, int n, float g = .52f) {
    return {fb(p, n, g), fb(p + P{123, 61, 21}, n, g), fb(p + P{-53, -31, 81}, n, g)};
}

// Shape controls and local cap acceleration share a unit chord space.
enum Kind { MASS, PLAIN, BREAK, WEDGE, SCARP, ASH, ORE, NK };
struct Knot {
    float lon, lat, r;
};
struct Segment {
    P a, v, center, across;
    float r, dr, inv, range;
    int kind, channel;
};
inline P cross(P a, P b) { return {a.y * b.z - b.y * a.z, a.z * b.x - b.z * a.x, a.x * b.y - a.y * b.x}; }
vector<Segment> segments;
constexpr int G = 48;
vector<int> grid[G * G * G];
int ix(float x) { return clamp(int((x + 1.f) * (G / 2)), 0, G - 1); }
void line(int kind, int channel, initializer_list<Knot> knots) {
    vector<Knot> path(knots);
    for (int n = 0; n < int(path.size()) - 1; n++) {
        auto k = path[n], b = path[n + 1], f = path[max(0, n - 1)],
             l = path[min(int(path.size()) - 1, n + 2)];
        P a = at(k.lon, k.lat), e = at(b.lon, b.lat);
        float length = (a - e).len();
        P t1 = (e - at(f.lon, f.lat)).unit() * (.93f * length);
        P t2 = (at(l.lon, l.lat) - a).unit() * (.93f * length);
        auto spline = [&](float u) {
            return (a * (1 - cubic(u)) + e * cubic(u) + t1 * (u * sqr(1 - u)) - t2 * (u * u * (1 - u)))
                .unit();
        };
        int m = max(1, int(ceilf(length / (D * (kind == SCARP || kind == BREAK || kind == WEDGE ? .35f : 2.4f)))));
        for (int j = 0; j < m; j++) {
            float t0 = float(j) / m, t = float(j + 1) / m;
            P p = spline(t0), q = spline(t), mid = (p + q) * .5f, v = q - p;
            float u = mix(k.r, b.r, t0), w = mix(k.r, b.r, t);
            float bw = (max(u, w) * (kind == SCARP ? 2.0f : 1.f) + (kind == SCARP ? 2.0f
                                                                     : kind == WEDGE ? 5.f
                                                                                    : 13.f)) *
                           D +
                       v.len() * .5f;
            auto id = segments.size();
            segments.push_back({p, v, mid, cross(p, q).unit(), u, w - u, 1.f / max(v.dot(v), 1e-12f),
                                bw * bw, kind, channel});
            for (int i = ix(mid.x - bw); i <= ix(mid.x + bw); i++)
                for (int y = ix(mid.y - bw); y <= ix(mid.y + bw); y++)
                    for (int z = ix(mid.z - bw); z <= ix(mid.z + bw); z++)
                        grid[(i * G + y) * G + z].push_back(id);
        }
    }
}
#include "geography.hpp"
struct Node {
    float h;
    unsigned char r, g, b, rough, crust, ejecta, lava, scarp, talus, relic, young, bronze;
};
inline unsigned char tone(float a) { return (unsigned char)clamp(int(a + .5f), 0, 255); }
inline unsigned char mask(float v) { return tone(v * 255); }
inline P blend(P a, P b, float f) { return a + (b - a) * f; }
#include "relax.hpp"
struct Site {
    P o, e, n;
    Site(float x,float y): o(at(x,y)),e(at(x+90,0)),n(at(x,90+y)) {}
    float range(P p) const {return (p-o).len()*R;}
};
const Site bend{16.92,4.69}, scar{16.48,5.32}, north{10.29,35.63};
struct Fault { float nearest=1, side=0, width=0; };

// Old crater and beveled benches. A short west sector of the wall was
// dropped below the level of the later flood. Arc and floor share a datum.
struct Bowl { float h=0, rim=0, floor=0, peak=0, damage=0; };
inline Bowl brokenRim(P p,float meso,float fine,float chips) {
    if(scar.range(p)>182)return {};
    float x=p.dot(scar.e)*R,y=p.dot(scar.n)*R;
    float rr=hypotf(x,y), u=x/max(rr,1.f),v=y/max(rr,1.f);
    float rock=fb({u*4,v*4,rr*.032f},3,.38f);
    float facet=fb({x*.11f,y*.11f,rr*.075f},4,.47f);
    float r=rr/70.f+.017f*rock+.03f*meso+.005f*facet+.013f*fine;
    float fail=smooth(21,-58,x+.53f*y+14*meso+7*fine);
    float tal=smooth(1.37,.85,r)*fail,inside=smooth(.97,.64,r);
    float arc=gauss((r-1)/(.104f+.063f*fail));
    float terrace=gauss((r-.863f-.027f*facet)/.053f);
    float apron=gauss((r-1.05f)/.37f);
    float uplift=arc*(1.38f+.28f*rock+.24f*facet)+terrace*.26f+.19f*apron;
    float cut=(uplift*(1- .83f*fail) - (1.36f+.28f*fail)*inside
        +(.064f*rock+.046f*facet+.054f*fine+.025f*chips)*apron - 1.35f*tal);
    return {cut,arc*(1-.75f*fail),inside,0,apron};
}

// Terrace collapse and rebound in the younger northern impact. Keep
// a broad dark melt sheet inside, punctuated by a broken central rise.
inline Bowl excavation(P p,float fine,float meso,float chips) {
    if(north.range(p)>240)return {};
    float x=p.dot(north.e)*R,y=p.dot(north.n)*R,d=hypotf(x,y);
    float u=x/max(d,1.f),v=y/max(d,1.f);
    float butt=fb({u*4,v*4,d*.014f},3,.39f),edge=fb({x*.079f,y*.079f,d*.09f},4,.46f);
    float r=d/80.f+.039f*butt+.014f*edge+.032f*meso+.014f*fine;
    float inner=smooth(1.04,.626f,r+.017f*butt);
    float peak=gauss(hypotf(x+2+fine*3,y-1+meso*3)/11);
    float wall=gauss((r-.866f)/.175f);
    float shift=r+.029f*edge+.028f*butt+.010f*chips;
    float bench=.45f*((1+.52f*butt)*(smooth(.743,.797,shift)-.5f)
       +(1-.65f*butt)*(smooth(.816,.86,shift+.047f*meso)-.5f)
       +smooth(.908,.941,shift-.052f*butt)-.5f);
    float rim=gauss((r-1.006f)/.076f);
    float apron=gauss((r-1.02f)/.27f);
    float h=1.21f*rim*(1+.27f*edge+.23f*butt)+.36f*apron-2.44f*inner+
        wall*(bench+.15f*edge+.095f*fine+.065f*chips)+peak*(1.28f+.76f*fine+.6f*chips+.46f*edge);
    return {h,rim,inner,peak,wall};
}

Node surface(P p){
    P km=p*R;
    float near=smooth(1090,385,bend.range(p));
    float tail=smooth(-.061f,-.32f,p.z)*smooth(.66f,.86f,p.x);
    float northBasin=smooth(.24f,.69f,p.z)*smooth(.36f,.78f,p.x);
    float northArea=smooth(1010,330,north.range(p));
    float province=fb(rotate(p)*4.13f,4,.58f);
    P bwarp=field(rotate(km)*.00144f,5,.498f);
    P wr=field(km*.00475f,5,.474f);
    float granite=fb(km*.00227f+wr*.29f,5,.56f);
    float meso=fb(rotate(km)*.0104f+wr*.47f,5,.54f);
    float fine=fb(km*.055f+wr*.21f,5,.52f);
    float chips=fb(rotate(km)*.273f,3,.53f);
    float breccia=fb(rotate(km)*.021f+wr*.48f,5,.56f);
    P fabric=field(rotate(km)*.0183f,4,.46f);
    float flaws=fb(rotate(km)*.0121f+wr*.71f+fabric*.23f,4,.51f);
    float seams=fb(rotate(rotate(km))*.0087f+wr*.58f+fabric*.12f,4,.44f);
    P mass=(p+bwarp*.029f+wr*.022f).unit();
    P shear=(p+wr*(.0076f-.0045f*near+.014f*northBasin+.003f*tail)).unit();
    float trail=smooth(2.63f,2.03f,p.z/D)*near;
    P q=(p+wr*(.00205f-.00151f*trail)).unit();
    array<float,NK> g;
    g.fill(-90);
    Fault faults[32];
    uint32_t active=0;
    for(int id:grid[(ix(p.x)*G+ix(p.y))*G+ix(p.z)]){
        const auto &a=segments[id];
        P diff=p-a.center;
        if(diff.dot(diff)>a.range)continue;
        P b=(a.kind==SCARP?p:a.kind==WEDGE?q:a.kind==BREAK?shear:a.kind==ORE?q:mass)-a.a;
        float t=sat(b.dot(a.v)*a.inv);
        P d=b-a.v*t;
        float ds=d.dot(d), r=a.r+a.dr*t;
        if(a.kind==SCARP){
            auto &f=faults[a.channel];
            if(ds<f.nearest){
                active|=1u<<a.channel;
                f={ds,b.dot(a.across)*R,r*RAD};
            }
        }else g[a.kind]=max(g[a.kind],r-sqrtf(ds)*(1+ds*.0416667f+.0047f*ds*ds)/D);
    }
    float exposed=g[MASS]+.93f*granite+.56f*meso+.27f*fine+.12f*chips;
    float basin=g[PLAIN]+.61f*granite+.52f*meso+.31f*fine;
    float d=g[BREAK]*RAD+(1-.58f*near)*(18*meso+8*breccia+6*fine+1.8f*chips);
    float core=g[WEDGE]*RAD+(1-.50f*trail)*(6.6f*meso+7.1f*breccia+3.7f*fine+2.3f*chips);
    // En echelon cracks and scattered basement interrupt the southern throw.
    float damage=.64f*granite+.69f*wr.x+.31f*flaws+.22f*meso+.18f*breccia;
    d+=tail*(-17.f+38*damage)+northBasin*(-8+99*damage)+
       (19.f-9*near)*seams+(24.f+4*near)*wr.y+12.f*flaws+5.f*breccia;
    float dry=smooth(-4.1f,3.65f,exposed+1.18f*damage);
    float dark=smooth(-4,3,basin+.92f*meso);
    float splinter=smooth(-14,17,core);
    float cleft=smooth(-19,13,d);
    // A series of surviving, staggered dark floor exposures in the south.
    float remnant=smooth(-13,10,d+.23f*seams)*tail;
    float southRun=smooth(-.082f,-.21f,p.z)*smooth(.71f,.79f,p.x);

    float ash=smooth(-2.7,3.3,g[ASH]+1.4f*granite+.52f*meso);
    float shoulder=0,fall=0,offset=0;
    // Each normal fault consists of overlapping lengths of steep and
    // shallow scarp, secondary steps, slumps and local rubbly fans.
    while(active){
        int i=__builtin_ctz(active);active&=active-1;
        auto &f=faults[i];
        float w=f.width;
        float s=f.side+min(w,62.f)*(.38f*meso+.14f*fine+.13f*flaws+.09f*chips);
        float lane=gauss(s/(.67f*w));
        float along=smooth(2.1f,.67f,sqrtf(f.nearest)*R/w);
        float strength=along*smooth(-.98f,.43f,.65f*wr.y+.52f*seams+.28f*fine+.17f);
        float ledge=gauss((s+.18f*w)/(.12f*w))+ .65f*gauss((s-.28f*w)/(.065f*w));
        float drop=(smooth(-.42f,-.32f,s/w)+.65f*smooth(-.08f,.065f,s/w)+.56f*smooth(.21f,.31f,s/w)-1.15f);
        shoulder=max(shoulder,strength*ledge);
        fall=max(fall,strength*gauss((s+.48f*w)/(.35f*w))*smooth(-.3f,.54f,flaws+breccia));
        offset+=strength*lane*(drop+.16f*breccia)*min(1.f,.19f+w*.011f);
    }
    // The predating target rock. Strata break laterally. Shared height
    // and compositional fields couple stair steps to the rock in them.
    float bench=smooth(-.15f,.11f,flaws+.2f*meso)-.51f;
    float ledges=.44f*bench+.31f*(smooth(-.1,.17,seams)-.47f);
    float texture=.38f*meso+.21f*breccia+.128f*fine+.048f*chips+ledges;
    float rake=fb(rotate(km)*.0248f+fabric*.49f+wr*.78f,5,.48f);
    float faces=.25f*(smooth(.01f,.18f,rake+.19f*breccia)-.5f)+.09f*rake;
    float mottled=.64f*province+.75f*granite+.21f*wr.x+.31f*meso;
    float level=-1.8f+.30f*province+.17f*bwarp.y;
    auto old=impacts::sample(p.x,p.y,p.z,false);
    float pre=level+1.26f+2.43f*dry-2.93f*dark+1.12f*mottled+texture+faces+.85f*old.km;
    float rift=smooth(-69,48,d+16.f*meso+9*breccia);
    float slip=.52f*smooth(-126,-98,d+13*seams)+.63f*smooth(-68,-36,d+9*breccia);
    float step0=smooth(-46,-34,d+14*seams+7*rake);
    float step1=smooth(-13,-4,d+9*flaws+5*fine);
    float step2=smooth(4,18,d+15*seams+5*breccia);
    float edge=smooth(114,25,abs(d));
    // Interrupted blocks downthrown by unequal amounts.
    float submerge=1-.315f*tail-.18f*northBasin;
    float crest=edge*(smooth(-48,-43,d+19*flaws+11*rake)-
                   smooth(-17,-10,d+18*flaws+7*fine));
    pre+=crest*(.8f+.42f*seams+.31f*rake);
    pre+=offset*1.37f+faces*edge+(.42f*seams+.36f*rake)*edge
       -submerge*(.58f*slip+1.24f*step0+1.34f*step1+.91f*step2+2.86f*rift);
    Bowl cut=brokenRim(p,meso,fine,chips);
    float slab=level-1.42f+1.87f*smooth(-37,28,core)+.61f*splinter+.31f*meso+
        .47f*ledges+.14f*fine+.048f*chips+.48f*offset+.72f*old.km+.22f*rake+
        .27f*smooth(3,11,core+9*flaws+5*fine)+.32f*smooth(24,32,core+12*seams+5*rake)+
        .48f*faces+.14f*breccia;
    // A separate set of small detached splinters emerges through thin flows.
    float surviving=smooth(-7,9,core+1.72f*rake+1.68f*chips);
    slab=mix(slab,level-.87f+1.88f*surviving+.22f*meso+.21f*breccia+.16f*fine+
        .19f*seams+.13f*old.km+.12f*chips+.24f*ledges+.17f*rake,trail);
    // Uplifted foundation ties both surviving sectors to the old rim.
    float breach=smooth(12,-72,p.dot(scar.e)*R+.52f*p.dot(scar.n)*R+12*meso+6*fine);
    float wall=smooth(115,76,scar.range(p)+8*meso+6*fine)*(1-.61f*breach);
    slab=mix(slab,level+.72f+.18f*breccia+.11f*fine+.13f*meso+.31f*old.km+
        .12f*ledges+.18f*rake+.07f*chips,.95f*wall)+cut.h-.26f*breach*wall;
    float dent=gauss((core+6*flaws+3*fine)/16);
    slab+=dent*(.24f*rake+.47f*ledges+.26f*seams+.22f*fine+.11f*chips);
    float tilt=near*(.38f*meso+.19f*breccia+.35f*seams+.21f*rake);
    slab+=.23f*smooth(-.28f,.06f,tilt)*smooth(-27,8,core);
    pre=mix(pre,max(pre,slab),max(wall,smooth(-90,-26,core)));
    float pressure=fb(rotate(km)*.006f+wr*.33f+fabric*.064f,4,.45f);
    float lip=gauss((pressure+.17f*meso+.043f*fine)*9)*smooth(.05f,.74f,wr.x+.3f*seams+.2f*meso);
    float flow=fb(rotate(km)*.0032f+wr*.33f,5,.49f);
    float front=smooth(-.027f,.12f,flow+.19f*meso+.07f*fine);
    float toe=gauss((flow+.22f*meso+.055f*fine)*24);
    float ghosts=smooth(.17f,.87f,wr.z+.31f*breccia+.32f*meso)*old.rim*old.rim;
    float lavaH=level+.12f*flow+.085f*toe+.093f*ghosts+.082f*offset+.041f*meso+.021f*breccia+.018f*fine+.005f*chips
        +.166f*lip+.095f*front+.073f*fall;
    float history=sat(.55f+.37f*mottled+.18f*wr.y+.27f*province);
    float base=mix(.29f+.57f*history,.076f,rift);
    float late=smooth(1.f,.1f,rift)*smooth(.2f,.85f,history);
    float cover=smooth(-.22f,.22f,lavaH-pre);
    float mantle=smooth(-.59f,.43f,lavaH-pre);
    float h=mix(pre,lavaH+base*.115f*(pre-lavaH)+(.058f+.45f*late)*old.km+.64f*late*texture+(.18f+.16f*wr.x)*faces,cover);
    float faultDensity=max(shoulder,gauss((d+17)/36)*(.65f+.25f*seams))*(1-.83f*cover);
    float bank=smooth(-.9f,.59f,h-level+.39f*granite);
    float blocks=sat(smooth(-19,31,core)*(1-.81f*mantle)+smooth(-18,58,core)*.23f);
    // A shallow, dusty floor inherits pale rubble beneath the last ledge.
    float rubbleFan=cut.floor*(1-breach)*(.51f+.23f*meso+.17f*breccia+.13f*fine);
    blocks=max(blocks,.96f*wall*(1-.87f*mantle)+.88f*rubbleFan);
    blocks=sat(mix(blocks,(1-.91f*mantle)*surviving,trail)*(1-.34f*dent));
    float fringe=smooth(-.64f,.93f,.77f*meso+.68f*granite+.63f*wr.x+.3f*breccia+.17f*fine);
    float coverage=sat(dry*(1-.78f*max(dark,rift))+.12f*bank+.12f*ash);
    float light=sat(coverage*(1-.78f*mantle)*(.74f+.29f*fringe+.075f*ash));
    float ribs=edge*sat(.24f+.43f*flaws+.38f*seams+.31f*meso+.24f*breccia)*smooth(-.22f,.08f,h-level);
    float shelf=smooth(-135,-81,d+20*wr.z+10*meso)*smooth(15,-16,d+6*breccia);
    float lipRock=shelf*(.87f+.18f*rake+.09f*fine)*(1-.87f*mantle);
    light=sat(light+.53f*ribs+.34f*crest*(1-.61f*cover)+.32f*lipRock);
    light=max(light,sat(blocks*.94f+.2f*cut.rim));
    light*=1-.59f*southRun*cleft;
    float lows=sat(.32f*dark+.68f*mantle+.82f*cleft+.17f*rift)*(1-.94f*blocks);
    lows*=1-.33f*late-.14f*tail*(1-.45f*cleft)-.16f*northBasin;
    lows=max(lows,remnant*.69f);
    h-=.16f*remnant;
    float oldrock=sat(.52f+.28f*province+.21f*granite+.15f*flaws+.23f*wr.x);
    float patches=.087f*granite+.055f*meso+.041f*breccia+.032f*fine+.021f*chips+.022f*flaws;
    P shield=blend({54,68,82},{109,120,131},oldrock);
    P plain=blend({53,68,83},{30,45,60},sat(.88f*cleft+.22f*rift+.16f*flow));
    plain=plain*(1+.084f*flow+.04f*front+.028f*meso+.021f*fine+.016f*chips+.092f*lip+.063f*toe+.021f*offset);
    P stone=blend({109,119,129},{151,160,169},ash);
    stone=blend(stone,{184,191,199},blocks*.82f);
    P col=blend(shield*(1+patches*.88f),plain,lows);
    col=blend(col,stone*(1+patches*.73f),light);
    col=col*(1+(.092f*old.rim+.046f*old.ejecta-.143f*old.floor+.026f*old.uplift)*(1-.78f*cover));
    col=blend(col,{172,181,193},sat(.25f*faultDensity+.095f*fall+.31f*cut.rim+.15f*lipRock));
    col=blend(col,{64,78,93},cut.floor*.16f);
    // Pale, freshly exposed rock lies just above individual terrace scarps.
    float ledge=smooth(.16f,.88f,granite+.57f*seams+.31f*meso);
    col=col*(1+.075f*ledge*lipRock+.084f*smooth(.22f,.85f,blocks)+.046f*front*(lows-.47f)+.035f*pressure*(1-.59f*lows)+.028f*breccia*bank+
        .031f*granite+.046f*ledges-.032f*near+.021f*rake+.024f*faces+
        .079f*ribs+.041f*ash-.047f*dark+.041f*late);
    auto young=impacts::sample(p.x,p.y,p.z,true);
    Bowl pit=excavation(p,fine,meso,chips);
    float dust=sat(young.ejecta+.82f*young.rays);
    float fresh=sat(young.rim+.55f*young.uplift+young.floor+young.ejecta);
    h+=young.km*(.85f-.10f*cover)+pit.h;
    float broad=smooth(470,159,(p-at(15.47,28.21)).len()*R);
    col=col*(1+.086f*young.rim-.165f*young.floor+.052f*young.uplift);
    col=blend(col,{159,171,180},sat((.32f*young.rim+.15f*young.uplift)*broad));
    col=blend(col,{188,199,213},.165f*dust*(1-.65f*lows));
    col=col*(1-.21f*pit.floor+.084f*pit.damage);
    col=blend(col,{171,178,187},sat(.51f*pit.rim+.52f*pit.peak+.16f*pit.damage+.076f*pit.floor));
    float bronze=0;
    if(g[ORE]>-4){
        float r=north.range(p);
        float buried=fb(km*.026f+wr*.94f,5,.58f);
        float spots=.24f*granite+.27f*meso+.54f*fine+.49f*chips+.65f*buried+.32f*flaws;
        bronze=smooth(-.86f,.73f,g[ORE]+.29f*meso)*smooth(.019f,1.03f,spots+.287f*g[ORE])*
               smooth(71,98,r)*smooth(797,310,r)*(1-.64f*fresh);
        col=blend(col,P{119,98,79}*(1+.11f*buried+.092f*chips),bronze);
        h+=bronze*(.074f+.053f*chips);
    }
    // Concentrated comminution and irregular clasts on retreating margins. The
    // deposition boundary is defined in local arc distances, not UV space.
    if(near>0 || northArea>0){
        float cuts=fb(rotate(km)*.125f+fabric*.62f,4,.47f);
        float rubble=fb(km*.43f+fabric*.96f,3,.52f);
        float phase=fb(km*.044f+wr*.39f+fabric*.31f,4,.41f);
        float slump=smooth(-.36f,.24f,(.47f*phase+.37f*rake+.46f*flaws));
        float displacement=smooth(-.11f,.04f,phase+.19f*cuts)-.5f;
        float slope=sat(faultDensity+fall+cut.damage+pit.damage+.51f*blocks+.42f*light);
        float plates=smooth(.1f,.43f,phase+.25f*cuts)*(.65f+.38f*meso);
        float amount=sat(near+northArea);
        float grit=amount*(.104f+.896f*slope);
        h+=grit*(.122f*displacement+.064f*cuts+.037f*rubble+.053f*slump+.08f*plates+.026f*fine);
        // Sub-kilometre rockfalls, concentrated near breaks in slope.
        float stonefall=fb(rotate(km)*1.28f+fabric*.82f,3,.50f);
        float scree=smooth(-.33f,.55f,cuts+.32f*chips+.54f*slump);
        float terrace=smooth(-.07f,.04f,cuts+.32f*chips+.16f*phase)-.5f;
        float clasts=grit*(.54f*scree+.49f*sat(fall+pit.damage+cut.damage+dent+.6f*blocks));
        h+=clasts*(.081f*terrace+.048f*stonefall+.028f*rubble);
        col=col*(1+clasts*(.072f*terrace+.087f*stonefall+.06f*rubble-.116f*dent));
        float vein=gauss((phase+.14f*rubble)*13);
        col=col*(1+grit*(.065f*chips+.049f*rubble+.034f*cuts-.076f*vein-.046f*slump+.043f*plates));
    }
    float rough=sat(.81f+.089f*light+.043f*fine+.04f*chips+.047f*faultDensity-.094f*dust-.068f*lows);
    return {h,tone(col.x),tone(col.y),tone(col.z),mask(rough),mask(light),
        mask(dust),mask(mantle),mask(faultDensity),mask(fall),mask(blocks),
        mask(max(fresh,pit.rim+pit.floor)),mask(bronze)};
}
int main(int argc, char **argv) {
    if (argc < 3 || (argc > 4 && argc != 7)) {
        cerr << "terrain WIDTH output_folder [threads] [relativeLon latitude widthKm]\n";
        return 1;
    }
    auto start = chrono::steady_clock::now();
    int w = atoi(argv[1]);
    bool tile = argc >= 7;
    int h = tile ? w : w / 2;
    string out = argv[2];
    filesystem::create_directories(out);
    int threads = argc >= 4 ? atoi(argv[3]) : 12;
    float lon = tile ? atof(argv[4]) : 0, lat = tile ? atof(argv[5]) : 0, width = tile ? atof(argv[6]) : 0;
    if (w < 2 || h < 2 || threads < 1 || threads > 256 || (tile && width <= 0) || (!tile && w % 2))
        return 1;
    P origin = at(lon, lat), east = at(lon + 90, 0), north = at(lon, lat + 90);
    compose();
    impacts::init();

    static_assert(sizeof(Node) == 16);
    vector<thread> pool;
    FILE *fp = fopen((out + "/surface.bin").c_str(), "wb");
    if (!fp) {
        perror("surface.bin");
        return 2;
    }
    vector<Node> storage(size_t(h) * w);
    for (int i = 0; i < h; i += 128) {
        int rows = min(128, h - i);
        Node *data = storage.data() + size_t(i) * w;
        atomic<int> cursor(0);
        auto fillrow = [&]() {
            for (int j = cursor++; j < rows; j = cursor++) {
                float v = .5f - (float(i + j) + .5f) / h, sy = sinf(v * PI), cy = cosf(v * PI);
                for (int u = 0; u < w; u++) {
                    float x = (float(u) + .5f) / w - .5f;
                    float a = 2 * PI * (x + .25f);
                    P p = tile ? (origin + (east * x + north * v) * (width / R)).unit()
                               : P{cosf(a) * cy, sinf(a) * cy, sy};
                    data[j * w + u] = surface(p);

                }
            }
        };
        for (int t = 0; t < threads; t++)
            pool.emplace_back(fillrow);
        for (auto &t : pool)
            t.join();
        pool.clear();
        if ((i % 512) == 0 || i + rows == h)
            cerr << "rows " << i + rows << "/" << h << " time "
                 << chrono::duration<float>(chrono::steady_clock::now() - start).count() << "s\n";
    }
    settle(storage, w, h, tile, (tile ? width : 2 * PI * R) / w, threads);
    if (fwrite(storage.data(), sizeof(Node), storage.size(), fp) != storage.size())
        return 2;
    if (fclose(fp) != 0) {
        perror("surface.bin");
        return 2;
    }
}
