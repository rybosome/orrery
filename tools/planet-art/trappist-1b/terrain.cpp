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
constexpr float PI = 3.141592654f, D = PI / 180, R = 7119, RAD = R * D;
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
enum Kind { TROUGH, ISLE, RIM, LAVA };
struct Knot {
    float lon, lat, r;
};
struct Segment {
    P a, v, center;
    float r, dr, inv, range;
    int kind, channel;
};
vector<Segment> segments;
constexpr int G = 40;
vector<int> grid[G * G * G];
int ix(float x) { return clamp(int((x + 1.f) * (G / 2)), 0, G - 1); }
void line(int kind, int channel, initializer_list<Knot> knots) {
    auto k = *knots.begin();
    for (auto b = knots.begin() + 1; b != knots.end(); b++) {
        P a = at(k.lon, k.lat), e = at(b->lon, b->lat);
        // Subdivide along unit sphere. Distance is angular for wide strokes.
        int count = max(1, int(ceilf((e - a).len() / (D * 6))));
        for (int l = 0; l < count; l++) {
            float t0 = float(l) / count, t1 = float(l + 1) / count;
            P s = (a + (e - a) * t0).unit(), t = (a + (e - a) * t1).unit(), mid = (s + t) * .5f;
            float ra = mix(k.r, b->r, t0), rb = mix(k.r, b->r, t1);
            float f = kind == TROUGH ? 14.f : kind == LAVA ? 4.8f : 3.6f;
            float bw = (max(ra, rb) + f) * D + (s - t).len() * .5f;
            int id = int(segments.size());
            segments.push_back({s, t - s, mid, ra, rb - ra, 1.f / max((t - s).dot(t - s), 1e-9f),
                                bw * bw, kind, channel});
            for (int i = ix(mid.x - bw); i <= ix(mid.x + bw); i++)
                for (int j = ix(mid.y - bw); j <= ix(mid.y + bw); j++)
                    for (int z = ix(mid.z - bw); z <= ix(mid.z + bw); z++)
                        grid[(i * G + j) * G + z].push_back(id);
        }
        k = *b;
    }
}
#include "geography.hpp"
#include "breach.hpp"
float join(float a, float b, float w) {
    float h = max(0.f, 1 - fabsf(a - b) / w);
    return max(a, b) + .249f * w * h * h;
}
struct Node {
    float h;
    unsigned char r, g, b, rough, crust, ejecta, flows, front, fracture, ring, age, minerals;
};
inline unsigned char tone(float a) { return (unsigned char)clamp(int(a + .5f), 0, 255); }
inline unsigned char mask(float v) { return tone(v * 255); }
static const P breach = at(-7, 13), bEast = at(83, 0), bNorth = at(-7, 103);
Node surface(P p) {
    P km = p * R;
    float region = fb(rotate(p) * 4.2f, 4, .61f), stone = fb(p * 13.f, 5, .62f);
    float meso = fb(rotate(km) * .0102f, 6, .59f), grit = fb(km * .21f, 3, .63f);
    P wr = field(km * .0042f, 7, .527f);
    P warp = (p + wr * (D * .68f));
    P q = (warp + field(rotate(p) * 8.3f, 4) * (.033f)).unit();
    P ridge = (p + wr * (.009f)).unit(), bas = (warp + field(p * 19, 3) * .009f).unit();
    float trough = -100, isle = -100, arc = -100;
    float f[9];
    fill(f, f + 9, -100.f);
    for (int id : grid[(ix(p.x) * G + ix(p.y)) * G + ix(p.z)]) {
        auto &a = segments[id];
        P b = p - a.center;
        if (b.dot(b) > a.range)
            continue;
        b = (a.kind == TROUGH ? q : a.kind == LAVA ? bas : ridge) - a.a;
        float t = sat(b.dot(a.v) * a.inv);
        P d = b - a.v * t;
        float dist = d.dot(d);
        // chord-to-angle series
        float mm = a.r + a.dr * t - (sqrtf(dist) / D) * (1.f + dist * .04166667f + .0047f * dist * dist);
        if (a.kind == TROUGH)
            trough = max(trough, mm);
        if (a.kind == ISLE)
            isle = max(isle, mm);
        if (a.kind == RIM)
            arc = max(arc, mm);
        if (a.kind == LAVA)
            f[a.channel] = max(f[a.channel], mm);
    }
    // Older ground. The volcanic corridors are low before basalt is emplaced.
    auto old = impacts::sample(p.x, p.y, p.z, false);
    float oldtop = .86f * region + .67f * stone + .36f * meso;
    float bed = 3.73f - 8.2f * smooth(-6.6f, 6.8f, trough) + .79f * oldtop;
    float erosion = fb(km * .0151f + P{5, 17, -3}, 6, .57f);
    float ring = smooth(-1.28f, 1.19f, arc + .095f + .23f * erosion + .20f * stone);
    // Broken terrace scarps run roughly parallel to the basin. Deep cross faults
    // displace a few of them. Keep a distinct footprint well beyond the wall.
    P basin = at(12, 14);
    float basinRadius = (p - basin).len() * R;
    float transect = basinRadius + 22.f * meso + 34.f * stone;
    float edgeSet = fb(rotate(km) * .0023f, 5, .52f);
    float terrace = 0;
    for (float offset : {2180.f, 2290.f, 2450.f, 2570.f, 2680.f}) {
        float a = transect - offset - 44 * edgeSet;
        terrace += (gauss(a / 19) + .57f * gauss((a - 26) / 13) - .49f * gauss((a + 25) / 14));
    }
    float broken = fb(P{km.x * .00143f, km.y * .0033f, km.z * .00122f}, 4);
    float shear = gauss((broken + .33f * stone) * 13);
    float wallWork = terrace * (.62f + .30f * edgeSet) - .63f * shear;
    // Truncated fault blocks record collapse oblique to the basin rim.
    float fissure = fb(P{km.x * .0012f, km.y * .0044f, km.z * .00098f}, 4, .50f);
    float cleft = gauss((fissure + .35f * broken) * 15.f);
    wallWork += .33f * edgeSet - .46f * cleft;

    float up = smooth(-1.02f, 1.1f, isle + .43f * erosion);
    float remnants = max(ring, up);
    bed = join(bed, -3.35f + 6.84f * ring + oldtop * .40f + ring * wallWork * .95f, .7f);
    bed = join(bed, -3.15f + 5.6f * up + oldtop * .69f, .8f);
    float higher = fb(km * .00133f + wr * .06f, 4, .56f);
    float texture = fb(km * .044f, 5, .54f);
    float strata = fb(P{km.y * .006f, km.z * .009f - km.y * .0037f, km.x * .006f} + wr * .4f, 5);
    float crest = 1.f - abs(fb(km * .0096f + wr * .52f, 4, .41f));
    float relief = (.24f * texture + .37f * erosion + .48f * (crest - .62f) + .048f * grit) *
                   (.74f + remnants * .23f);
    bed += relief + old.km * (.86f - .34f * ring);
    // Preserve submerged craters only where magma can enter.
    float supply = smooth(-5, 1, trough);
    // Terrace remnants around an older confluence.
    float bx = p.dot(bEast) * R, by = p.dot(bNorth) * R;
    float cover = smooth(975, 510, (p - breach).len() * R);
    float localRim = 0, localHeight = 0;
    if (cover > 0) {
        float u = bx + .5f * by, v = by - .47f * bx;
        // Intermittent blocks of the old scarp exposed at the inlet. Build
        // against the first flood level, let younger layers rise past them.
        float e = fb(km * .026f, 5, .52f);
        float wedge = 53 + .124f * u - abs(v - 11 - 22 * sinf(u * .015f));
        float raft = 2.19f * smooth(-162, 145, u) + .31f * e + .14f * texture - 1.23f;
        raft -= 1.89f * smooth(20, -31, wedge + 28 * e);
        auto block = [&](float x, float y, float rx, float ry, float ht) {
            float t = 1.f - sqrtf(sqr((u - x) / rx) + sqr((v - y) / ry)) + .21f * e;
            raft = max(raft, ht * (smooth(-.165f, .55f, t))-.64f + e * .32f + .21f * texture);
        };
        block(-169, 9, 119, 39, 1.33f);
        block(-331, 12, 62, 20, 1.05f);
        block(-443, -8, 26, 11, .94f);
        block(89, -153, 128, 34, 1.1f);
        block(38, -170, 49, 14, .82f);
        block(-522, 359, 214, 53, 1.52f);
        block(-300, 434, 283, 151, 2.36f);
        block(390, -445, 272, 122, 1.8f);
        float d = sqrtf(bx * bx + by * by) / 88 + .060f * e + .012f * texture;
        float drowning = smooth(20, -75, bx);
        float slide = gauss((bx + 44 + 6 * e) / 9.f) * smooth(16, 62, by);
        float nick = gauss((by - 16 + 4 * texture) / 10.f) * smooth(38, 86, bx);
        float sector = smooth(-.26f, .30f, (by + bx * .24f) / 84 + .06f * e);
        localRim =
            (gauss((d - 1) * (10.6f + 5.3f * drowning)) + .21f * gauss((d - 1.08f - e * .047f) * 13.f)) *
            sector;
        raft = mix(raft, -.58f, smooth(1.39f, .68f, d)) + 1.19f * localRim;
        raft = max(raft, -.50f + localRim * 1.42f + .13f * texture);
        float scar = smooth(.53f, .12f, abs(d - 1)) * sector;
        // The western rim sinks under the flood and is breached twice.
        raft -= scar * (.50f * drowning + .71f * slide + .46f * nick + .18f * e);
        raft += .18f * texture * scar + .13f * fb(km * .13f, 4) * scar;
        raft += .23f * gauss((d - 1.2f - .086f * e) / .048f) * sector;
        localHeight = raft + (.47f - .26f * scar) * old.km - .088f * (1 - localRim) + .29f * scar;
        localHeight += .29f * gauss((bx - 198.f) / 93.f) * gauss((by - 93.f) / 64.f);
        localHeight +=
            .14f * fb(km * .094f, 5, .51f) * smooth(-.15f, .39f, raft) + .03f * fb(km * .63f, 3);
    }
    // Low volcanic rises on the reverse side. Collapse pits lie inside broad aprons.
    float vent = 0, caldera = 0, ash = 0;
    for (P center : {at(167, 22), at(145, -17), at(-76, 10), at(55, -64), at(94, 39)}) {
        P d = center - p;
        if (d.dot(d) > .053f)
            continue;
        float dist = R * d.len();
        float a = dist + 23 * meso + 7 * texture;
        float slot = smooth(131, 112, a) + .65f * smooth(89, 73, a) + .43f * smooth(52, 40, a);
        float collapse = gauss((a - 145) / 29);
        float radial = fb((d * (R / max(dist, .001f)) + wr * .088f) * 9.0f, 4, .57f) *
                       smooth(1270, 230, dist) * smooth(85, 220, dist);
        ash += gauss(a / 349) * (1 + .44f * meso) + radial * .75f;
        caldera += slot;
        vent += (5.1f * gauss(a / 680) - 1.6f * slot + .72f * collapse + .57f * radial) *
                smooth(1620, 1390, dist);
    }
    float sill = .24f * higher + .094f * stone + .043f * strata + vent;
    float level = sill - .48f;
    float unit = .09f, front = 0, edge = 0, scarp = 0;
    const float toneByAge[] = {54, 46, 53, 42, 49, 54, 43, 41, 50};
    float rockTone = 55;
    float flowLine = 0;
    // Down-flow foliation and cooling bands at irregular scales.
    float t = km.z - .47f * km.y + km.x * .22f;
    float veinNoise = fb(P{km.x * .0012f, km.y * .0016f, t * .010f} + wr * .41f, 5);
    float dike = fb(P{km.x * .005f, km.y * .007f, t * .046f} + wr * .57f, 4);

    float lobes = fb(km * .0132f + wr * .5f, 5, .53f);
    // Successive deposits. Terrain left standing divides each local flow.
    for (int i = 1; i <= 8; i++)
        if (f[i] > -2.3f) {
            float ab = f[i] + .13f * lobes + .083f * noise(rotate(km) * .029f + P{1.32f * i, 4, 1}) +
                       .18f * veinNoise;
            float d = ab * RAD;
            float fringe = smooth(-3.0f, 5.4f, d);
            float bank = gauss((d - 9) / 8);
            float stamp = (.163f + .05f * float(i % 3)) * (1 - .52f * cover);
            float ds = fringe * (stamp + .070f * smooth(0, 85, d)) + .05f * bank;
            level += ds;
            front = mix(max(front, bank), bank, fringe * .72f);
            edge = mix(max(edge, gauss(d / 5.3f)), gauss(d / 5.3f), fringe * .81f);
            unit = mix(unit, i * .12f, fringe);
            float margin = smooth(-30, 0, d) * smooth(162, 0, d);
            // Successive veneers leave discontinuous ridges that follow the front.
            float veneer =
                smooth(-.14f, .34f, veinNoise + .36f * stone) * gauss((d - 15 + 9 * lobes) / 7);
            level += .105f * veneer;
            float ripple = gauss((d - 28 - 17 * lobes) / 13);
            rockTone = mix(rockTone, toneByAge[i] + lobes, fringe);
            float lap = smooth(38, 2, d) * smooth(-9, 1, d);
            float lobe = smooth(-5, 3, d) * smooth(110, 10, d);
            rockTone += 2.4f * lobe + 3.5f * lap - 2.85f * gauss((d + 5) / 6.3f) + 3.45f * veneer;
            level += .074f * lap;
            scarp = mix(scarp, 0.f, fringe) + .86f * margin + .38f * ripple;
            flowLine =
                mix(flowLine, 0.f, fringe) + gauss((d - 3) / 5) + .61f * gauss((d - 31 - 9 * lobes) / 5);
            level += .078f * ripple;
            if (d > -200 && d < 200) {
                float m = d + 10 * lobes + 6 * dike;
                float step =
                    gauss((m - 56 - 57 * veinNoise) / 5.1f) + gauss((m + 41 + 32 * veinNoise) / 4);
                flowLine += step * (.7f + .25f * strata);
                level += .086f * step;
            }
        }
    // Gentle compression fronts and localized, branching fracture sets.
    P sl = rotate(km) + wr * 11;
    float faults = 0, fracture = 0;
    for (int i = 0; i < 2; i++) {
        float s = (i ? sl.x : sl.z) * .0063f + fb(sl * .0032f + P{8, 1, 6}, 3) * .35f;
        float a = (s - roundf(s)) * 159;
        float weight = smooth(.04f, .7f, fb(sl * .0036f + P{3, i * 9.f, 5}, 3)) * (i ? .57f : 1.f);
        faults += weight * (.22f * gauss((a + 2.9f) / 5.4f) - .09f * gauss((a - 2) / 2.8f));
        fracture += weight * gauss(a / 1.9f);
    }
    float plate = fb(km * .0217f + wr * .35f, 4, .57f);
    float rough = smooth(-.3f, .72f, meso + .81f * strata + unit * .23f);
    level += .044f * meso + .022f * plate + (.012f + .027f * rough) * texture + .008f * grit;
    bed = mix(bed, level + localHeight - .12f * plate - .23f * (unit - .6f), cover);
    // A few strong volcanic fissures trending with the long reach.
    float pressure = gauss((veinNoise - .1f) * 9) * smooth(.1f, .64f, meso);
    level += .074f * pressure + .06f * veinNoise;
    // Brittle extension in local plate patches. Fractures stop at a
    // material change or at the leading edge of a later sheet.
    float sheared = fb(P{km.x * .013f, km.y * .014f, t * .089f} + wr * .32f, 4);
    float crack = gauss((sheared + .13f * veinNoise) * 25) * smooth(.14f, .61f, plate + .33f * meso);
    float boulders = fb(km * .32f, 4, .5f);
    float blocks = fb(km * .077f + wr * .53f, 4, .59f);
    float ridgelets = gauss(3.8f * sheared) - .41f;
    float aa = sat(rough * rough + sat(front) + scarp * .23f);
    float fragment = (.035f * blocks + .018f * boulders + .046f * ridgelets) * aa;
    level += fragment - .033f * crack;
    fracture += crack;
    float range = fb(P{km.y * .0045f, km.z * .017f + km.y * .0031f, km.x * .015f} + wr * .6f, 5, .55f);
    float massifs = smooth(.08f, .62f, range + .51f * crest);
    bed += ((.32f * range + .29f * (massifs - .52f)) * (1 - cover) + .071f * blocks + .023f * boulders) *
           (.63f + remnants);
    Inlet detail;
    if (cover > 0) {
        detail = distributaries(bx, by, km, wr, plate);
        level += cover * (detail.step - .20f);
        bed += cover * (detail.step - .20f) * smooth(-.02f, .45f, localHeight);
        fracture = fracture * (1 - .90f * cover) + cover * detail.trace;
        edge = max(edge, cover * detail.scar);
    }
    float delta = bed - level;
    float wet = supply * smooth(.20f - .16f * cover, -.10f + .08f * cover, delta);
    float h = mix(bed, level, wet) + faults * (1 - .93f * cover);
    // Older crests are low and shattered. Continuous talus drops into the apron.
    h += (1 - wet) * (.18f * range + .085f * texture) * remnants + .09f * wet * scarp;

    float rock = 1 - wet;
    auto now = impacts::sample(p.x, p.y, p.z, true);
    h += now.km;
    // Variable grain size, weathering and provenance. No viewing or sun vector.
    float lip = (old.rim * rock + now.rim + localRim * .41f);
    float eject = old.ejecta * rock + now.ejecta;
    float inter = old.floor * rock + now.floor;
    float mineral =
        fb(km * .00185f + wr * .21f, 5, .60f) * .36f + meso * .32f + texture * .21f + grit * .1f;
    float vein = smooth(.36f, .98f, mineral);
    float luma = 1 + .071f * region + .061f * stone + .034f * meso + .033f * texture + .039f * grit +
                 .045f * strata + .15f * ring + wallWork * .10f * ring;
    luma += .085f * range + .073f * (massifs - .42f) + .032f * blocks + .045f * erosion;
    float dust = gauss((delta + .10f) / .75f) * (1 - .89f * cover);
    float band = fb(km * .0035f + wr * .09f, 6, .54f);
    // Regional differences in the mix of dark breccia and pale material.
    // Less reflective old deposits flank the fresher southern excavation site.
    float south = gauss(((p - at(2, -36)).len() + .029f * stone + .016f * range) / .37f);
    float cap = gauss(((p - at(-3, 41)).len() + .046f * band) / .33f);
    float ancient = gauss(((p - at(118, 42)).len() + .08f * band) / .39f) +
                    gauss(((p - at(-102, -45)).len() + .11f * band) / .32f);
    luma *= 1 - .183f * south - .126f * cap - .167f * ancient;
    float iron = .20f * higher + .185f * mineral + .10f * erosion + .18f * band + .2f * ring;
    float weather = fb(rotate(km) * .00091f, 5, .61f);
    luma += .081f * weather;
    P high = P{110.f + 18.f * iron, 80.f - 2.f * iron, 62.f - 17.f * iron} * luma;
    high = high + (P{164, 151, 136} - high) * (vein * .68f);
    float lith = rockTone + .92f * stone + 1.16f * higher + .9f * strata + .8f * meso + 1.6f * grit +
                 1.45f * texture + 1.56f * rough + 1.14f * edge + 2.85f * front + 3.14f * veinNoise +
                 1.83f * dike + 4.1f * scarp + 4.67f * flowLine + 6.5f * dust + 10.4f * ash -
                 13 * caldera + 2 * range + 1.5f * blocks + 3.3f * ridgelets * aa;

    lith = mix(lith, 49 + detail.lum + 2.5f * veinNoise + 1.3f * dike + .97f * blocks + 1.5f * texture,
               cover * .85f);
    P basalt = P{lith * .979f, lith * .972f, lith * .998f} + P{2.2f, 1, -1.6f} * mineral;
    P col = high * rock + basalt * wet;
    col = col * (1 + .081f * lip + .085f * eject + .13f * (old.uplift * rock + now.uplift) -
                 .225f * inter - .23f * fracture);
    // Pale exposed scarps, dark buried foothills and talus, independent of lighting.
    float rimRock = sat(.82f * lip + .46f * eject);
    col = col + (P{193, 170, 145} - col) * sat(.102f * rimRock + .054f * remnants + .061f * dust * rock);

    float ray = sat(now.rays + .32f * old.rays * rock);
    col = col + (P{228, 217, 207} - col) * sat(.81f * ray + .106f * now.ejecta + .066f * now.rim);
    // Long faulted flanks with isolated pale rock and fall mantles.
    float fractureZone = gauss(4.25f * range) * smooth(-.04f, .54f, meso + .8f * band);
    float streak =
        gauss(5.3f * veinNoise) * smooth(-.16f, .47f, stone) * smooth(.14f, .60f, meso + .4f * dike);
    col = col + (P{197, 181, 164} - col) *
                    sat(.22f * fractureZone * rock + .041f * streak + .16f * rock * max(0.f, weather));
    // A few isolated, lightly mantled shoulders survive on the long wall.
    float clasts = gauss(3.5f * range) * smooth(.02f, .44f, stone + strata);
    float talus =
        sat(.21f * max(0.f, wallWork) * ring + .17f * clasts * remnants + .12f * rock * localRim);
    col = col * (1 - .10f * ring * cleft - .042f * cover * localRim);
    col = col + (P{204, 177, 148} - col) * talus;
    float rgh = .76f + cover * .061f * detail.lavaRough + .137f * rock + .081f * rough +
                .031f * texture + .048f * front - .11f * ray - .05f * unit * wet;
    return {h,
            tone(col.x),
            tone(col.y),
            tone(col.z),
            mask(rgh),
            mask(rock),
            mask(sat(ray + .49f * eject)),
            mask(unit * wet),
            mask(wet * max(front, edge)),
            mask(fracture),
            mask(ring * rock),
            mask(sat(.36f * now.rim + .44f * now.ejecta + now.floor)),
            mask(mineral * .45f + .5f)};
}
int main(int argc, char **argv) {
    if (argc < 3) {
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
    float lon = tile ? atof(argv[4]) : 0, lat = tile ? atof(argv[5]) : 0,
          width = tile ? atof(argv[6]) : 0;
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
    for (int i = 0; i < h; i += 128) {
        int rows = min(128, h - i);
        vector<Node> data(w * rows);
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
        if (fwrite(data.data(), sizeof(Node), data.size(), fp) != data.size())
            return 2;
        if ((i % 512) == 0 || i + rows == h)
            cerr << "rows " << i + rows << "/" << h << " time "
                 << chrono::duration<float>(chrono::steady_clock::now() - start).count() << "s\n";
    }
    if (fclose(fp) != 0) {
        perror("surface.bin");
        return 2;
    }
}
