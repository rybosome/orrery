// TRAPPIST-1 e. Spherical relief and materials, kilometres. The vector and
// deterministic noise primitives descend from the Cleft's terrain.cpp.
#include <fstream>
#include <sstream>
#include <limits>
#include <cassert>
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

using namespace std;
constexpr float PI = 3.141592654f, D = PI / 180, R = 5868, RAD = R * D;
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
inline P at(float a, float b) { return {cosf(a * D) * cosf(b * D), sinf(a * D) * cosf(b * D), sinf(b * D)}; }
inline P rotate(P p) {
    return {.8f * p.x - .48f * p.y + .36f * p.z, .6f * p.x + .64f * p.y - .48f * p.z, .6f * p.y + .8f * p.z};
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

enum Kind { SEA, ICE, FLOE, ROCK };
struct Knot {
    P a, v;
    float q;
    Knot(P a, P b) : a(a), v(b - a), q(1 / max(1e-14f, v.dot(v))) {}
    float d2(P p) const {
        P r = p - a;
        r = r - v * sat(r.dot(v) * q);
        return r.dot(r);
    }
};
struct Hill {
    P p;
    float h, r;
};
struct Uplift {
    vector<Knot> links;
    float h, r;
};
vector<Hill> peaks;
vector<Uplift> ridges;
// Conformal stereographic chart for coastal polygons only. Nothing is mapped
// onto the night side with this projection. Erosion and ice fields use xyz.
P plate(P p) {
    float k = 2 * R / (1 + p.x);
    return {p.y * k, p.z * k, 0};
}
inline float cross(P a, P b) { return a.x * b.y - a.y * b.x; }
constexpr int N = 448;
constexpr float S = 72;
struct Local {
    int kind;
    float h;
    bool inside;
    vector<Knot> edges;
};
struct Bin {
    vector<Local> surf;
    P center;
};
Bin bins[N][N];
int cell(float x) { return clamp((int)floorf(x / S) + N / 2, 0, N - 1); }
void insert(vector<P> path, int kind, float h) {
    vector<Knot> curve;
    float u = 1e9, v = 1e9, U = -1e9, V = -1e9;
    // Smoothed chords at a modest tension. Retain the broken shelf corners.
    auto point = [&](int i) { return plate(path[(i + path.size()) % path.size()]); };
    for (int i = 0; i < path.size(); ++i) {
        auto a = point(i), b = point(i + 1), c = point(i - 1), d = point(i + 2);
        auto tang = [&](P p) { return p * (.38f * min(1.f, 1.7f * (b - a).len() / max(p.len(), .0001f))); };
        auto l = tang(b - c), r = tang(d - a), pr = a;
        int m = kind == FLOE ? 1 : clamp(int((b - a).len() / 28) + 2, 2, 7);
        for (int j = 1; j <= m; j++) {
            float t = float(j) / m;
            P z = a * (1 - cubic(t)) + b * cubic(t) + l * (t * sqr(1 - t)) - r * (sqr(t) * (1 - t));
            curve.emplace_back(pr, z);
            pr = z;
            u = min(u, z.x);
            v = min(v, z.y);
            U = max(U, z.x);
            V = max(V, z.y);
        }
    }
    float L = kind == FLOE ? 1.7f : kind == ROCK ? 142.f : kind == ICE ? 240.f : 850.f;
    for (int i = cell(u - L * 2.6); i <= cell(U + L * 2.6); i++)
        for (int j = cell(v - L * 2.6); j <= cell(V + L * 2.6); j++) {
            Bin &B = bins[i][j];
            P p = B.center = {(i + .5f - N / 2) * S, (j + .5f - N / 2) * S, 0};
            bool inside = false;
            float d2 = 1e10;
            for (auto &e : curve) {
                if ((e.a.y > p.y) != ((e.a.y + e.v.y) > p.y) && p.x < e.a.x + (p.y - e.a.y) * e.v.x / e.v.y)
                    inside = !inside;
                d2 = min(d2, e.d2(p));
            }
            // The nearest edge can change by at most twice the cell radius.
            if (!inside && d2 > sqr(L * 2.6f + S))
                continue;
            B.surf.push_back({kind, h, inside, {}});
            Local &l = B.surf.back();
            float dist = sqrtf(d2);
            for (auto &e : curve)
                if (e.d2(p) <= sqr(dist + 1.46f * S))
                    l.edges.push_back(e);
        }
}
void load(string file) {
    ifstream src(file);
    string k, s;
    float h, r, lon, lat;
    int n;
    while (src >> k >> s >> h >> r >> n) {
        vector<P> pts;
        for (int j = 0; j < n; j++) {
            src >> lon >> lat;
            pts.push_back(at(lon, lat));
        }
        if (k == "peak") {
            peaks.push_back({pts[0] * R, h, r});
            continue;
        }
        if (k == "rise") {
            Uplift a{{}, h, r};
            for (int j = 1; j < n; j++)
                a.links.emplace_back(pts[j - 1], pts[j]);
            ridges.push_back(a);
            continue;
        }
        insert(pts, k == "sea" ? SEA : k == "rock" ? ROCK : k == "ice" ? ICE : FLOE, h);
    }
    assert(peaks.size() > 0 && ridges.size() > 0);
}
struct Border {
    float sea = -1250, pack = -240, rock = -148, floe = -3, rockH = 0;
};
Border coast(P p) {
    Border a;
    if (p.x <= -.22f)
        return a;
    P x = plate(p);
    const auto &bin = bins[cell(x.x)][cell(x.y)];
    P l = x - bin.center;
    for (auto &area : bin.surf) {
        bool inside = area.inside;
        float dist = 1e12f;
        for (const auto &e : area.edges) {
            float d2 = e.d2(x);
            if (d2 < sqr(.73f * S)) {
                P v = e.a - bin.center;
                if ((cross(l, v) > 0) != (cross(l, v + e.v) > 0) &&
                    ((cross(e.v, v) > 0) != (cross(e.v, v - l) > 0)))
                    inside = !inside;
            }
            dist = min(dist, d2);
        }
        float d = sqrtf(dist) * (.5f + .5f * p.x) * (inside ? 1 : -1);
        if (area.kind == SEA)
            a.sea = max(a.sea, d);
        if (area.kind == ICE)
            a.pack = max(a.pack, d);
        if (area.kind == ROCK && a.rock < d) {
            a.rock = d;
            a.rockH = area.h;
        }
        if (area.kind == FLOE)
            a.floe = max(a.floe, d);
    }
    return a;
}
// Differences of Voronoi distances pick out the gaps in drift ice.
struct Cell {
    float edge, id, r;
};
Cell fracture(float x, float y) {
    int a = floorf(x), b = floorf(y);
    float l = 1e8, u = 1e8, id = 0;
    for (int i = a - 1; i <= a + 1; i++)
        for (int j = b - 1; j <= b + 1; j++) {
            unsigned int h = i * 0xb5297a4dU + j * 0x68e31da4U;
            float d = sqr(i + .5f + .42f * hash3(h) - x) + sqr(j + .5f + .42f * hash3(h + 812) - y);
            if (d < l) {
                u = l;
                l = d;
                id = hash3(h + 989);
            } else if (d < u)
                u = d;
        }
    return {sqrtf(u) - sqrtf(l), id, sqrtf(l)};
}
struct Node {
    float km, bed;
    uint8_t r, g, b, roughness, water, ice, rock, snow, ground, shallow, drift, stress;
};
// Cap the steepest talus after sampling. Keep open sea flat. Each pass
// lowers a peak to a local envelope and leaves the shoreline in place.
void settle(vector<Node> &a, int w, int h, float step, bool region) {
    if (step > 6.5f)
        return;
    vector<float> b(w * h);
    for (int pass = 0; pass < 3; pass++) {
        for (int j = 1; j < h - 1; j++) {
            float lat = region ? 1.f : max(.08f, sinf(PI * (j + .5f) / h));
            for (int i = 0; i < w; i++) {
                int k = j * w + i;
                auto &p = a[k];
                b[k] = p.km;
                if (p.water || p.km < .094f)
                    continue;
                int l = i > 0    ? k - 1
                        : region ? k
                                 : k + w - 1,
                    r = (i < w - 1) ? k + 1
                        : region    ? k
                                    : k - w + 1;
                float e = min(a[l].km, a[r].km) + .76f * step * lat;
                float f = min(a[k - w].km, a[k + w].km) + .76f * step;
                b[k] = min(b[k], min(e, f));
            }
        }
        for (int k = w; k < w * (h - 1); k++) {
            a[k].km = b[k];
            if (a[k].bed > a[k].km)
                a[k].bed = a[k].km;
        }
    }
}
uint8_t code(float v) { return uint8_t(clamp(v + .5f, 0.f, 255.f)); }
float bend(float v) { return v * 1.74f / (1 + abs(v)); }
float ridged(P p, int n) {
    float v = 0, a = 1, w = 1;
    for (int j = 0; j < n; j++) {
        float h = sqr(1 - abs(noise(p)));
        v += w * h * a;
        w = sat(h * 1.64f);
        a *= .51f;
        p = rotate(p) * 2.141f + P{3.4f, 2, 4.6f};
    }
    return v;
}
P mixc(P a, P b, float x) { return a + (b - a) * x; }
const P narrow = at(-48.5591f, -6.2225f), tip = at(-42.16f, -7.24f), eastN = at(41.4409f, 0),
        northN = at(-48.5591, 83.7775);
Node samplePoint(P p, float pitch) {
    P w = p * R;
    float far = (p - narrow).len() * R, span = (p - tip).len() * R;
    float epic = smooth(440, 110, far), local = smooth(1650, 420, span);
    // Softening toward the anchored ice preserves the thread of water.
    float hold = smooth(0.8f, 0.3f, abs(p.z + .10f)) * smooth(-.08, .4, p.x) * smooth(-.96, -.73, p.y);
    float south = smooth(-.34, -.65, p.z), sc = mix(1.f, .24f, max(hold, local));
    float tect = fb(rotate(w) * .00127f, 5, .54);
    float small = fb(w * .0763f, 4, .55f), frost = fb(rotate(w) * .397f, 3);
    float finger = fb(rotate(w) * .0061f, 6, .59f);
    float detail = fb(w * .01571f + P{7, 2, 9}, 5, .58f);
    Border a = coast(p);
    float sizeIce = (101 + 132 * south) * sc;

    float anch = smooth(155, 15, far);
    float escarp = fb(rotate(w) * .319f, 5, .62f);
    float gravel = fb(w * 1.03f, 4, .55f);
    float stressNoise = fb(w * .00211f, 5, .48f);

    float amp = mix(sizeIce, 2.77f, epic);
    float gouge = (finger * .88f + detail * .41f + small * .14f + frost * .041f);
    float iceD =
        max(-a.sea + amp * gouge, a.pack + min(amp, 18.f) * (.56f * detail + .28f * small + .11f * frost));
    iceD += epic * (.62f * escarp + .35f * gravel) + local * (1 - epic) * 1.2f * small;
    float coastRock = a.rock +
                      mix(mix(56, 11, local), 5.3f, epic) * (.43f * detail + .49f * small + .28f * frost) +
                      epic * (1.26f * escarp + .61f * gravel);
    // Inlets dissect the old volcanic arc. The highest massifs survive inland.

    float arc = smooth(-.10f, .12f, p.z) * smooth(.82f, .4f, p.x);
    float saddle = 1;
    if (arc > 0)
        for (const auto &e : peaks)
            saddle = min(saddle, smooth(.14f, .67f, (w - e.p).len() / e.r));
    coastRock -= arc * saddle * (27 + 16 * tect + 8 * detail);
    float cove = smooth(170, 34, abs(a.rock));
    iceD += arc * cove * (7 + 75 * detail + 21 * small + 16 * frost);
    iceD += smooth(-.33, -.74, p.z) * (53 * detail + 16 * small + 24 * tect);

    // Wind-scoured ridges broaden away from the navigable slot.
    float coastalSlot = 1 - smooth(-3, 5, iceD);
    coastRock -= epic * coastalSlot * max(.0f, 1.f * a.rock);
    float clast = a.floe + .264f * frost + .167f * gravel + .19f * escarp;
    // Subsurface and exposed rock use the same uplifts. A trough filled with
    // ice cuts the old antistellar plateau in two. Basin depth stays negative.
    float broad = 0;
    if (iceD > -400) {
        P qp = (p + P{tect, detail + .3f * finger, finger} * .033f).unit();
        for (const auto &ridge : ridges) {
            float best = 1;
            for (auto &e : ridge.links)
                best = min(best, e.d2(qp));
            broad += ridge.h * expf(-best * sqr(R / ridge.r));
        }
    }
    float mtn = ridged((w + P{finger, detail, tect} * 21) * .0055f, 6);
    float trench = smooth(-400, 500, iceD);
    float foundation =
        -2.52f + trench * (1.18f + max(-1.f, broad) + .91f * tect + .55f * finger + .43f * (mtn - .76f)) +
        .25f * tect;
    float bed = min(foundation, -.045f - max(0.f, -iceD) * .002f);
    float frozen = 0, broken = 0;
    // On the coldward side drift ice packs into fields beside the main floes.
    if (iceD < 96 && iceD > -645 && far > 124) {
        float dark = smooth(.35, -.065, p.x);
        float zone = (1 - epic) * smooth(-44 - 196 * south - 285 * dark, 0, iceD) *
                     (.48f + .48f * finger + .18f * detail + .63f * dark + .12f * south - .28f * local +
                      .24f * stressNoise);
        if (zone > .1f) {
            P q = plate(p);
            Cell tile = fracture(q.x / 64 + .29f * finger, q.y / 37 + .35f * detail);
            float rafting =
                min(tile.edge - .08f - .1f * abs(detail), zone - .86f + .51f * tile.id + .17f * small);
            broken = smooth(.18, .01, tile.edge) * sat(zone);
            frozen = rafting;
            iceD = max(iceD, min(zone - .35f, rafting) * 20);
        }
    }
    float iceMargin = max(iceD, clast);
    float shoreD = max(coastRock, iceMargin);
    bool liquid = shoreD < 0;
    float shallow = liquid ? expf(max(coastRock, iceD) / mix(20, 2.7f, epic)) : 0;
    float snow = 0, ice = 0, basalt = 0, stress = 0, drift = 0, ground = 0, height = 0, rough = 0;
    P rgb;
    if (liquid) {
        bed = max(bed, max(coastRock * .033f, iceD * .018f));
        rgb = P{4.5f, 17.f, 32.f} + P{1.5f, 2.6f, 3.4f} * (.61f * tect + .19f * finger + .075f * detail) +
              P{9, 17, 20} * (shallow * (.68f + .24f * small + .17f * detail));
        rgb = rgb + P{46, 52, 59} * (local * (1 - epic) * smooth(-.61f, -.01f, coastRock) *
                                     smooth(-.45f, .33f, frost + .62f * small));
        rough = 52 + 6 * finger + 3 * detail;
    } else {
        float rockH = -1;
        if (coastRock >= 0) {
            float erosion = ridged((w + P{finger, detail, small} * 1.75f) * (.029f + .074f * epic), 6);
            float lava = 0, runoff = 0, incision = 0, rill = 0;
            float fault = ridged(w * .51f + P{escarp, small, detail} * .96f, 4) - .74f;
            for (auto &e : peaks) {
                P d = w - e.p;
                float k = d.len() / e.r;
                if (k >= 1.85f)
                    continue;
                // Fans emanating from different summits compete for radial drainage.
                // Domain shear separates tributaries toward the higher slopes.
                P dir = d * (1.f / max(.01f, d.len()));
                P warp = field(rotate(d) * .0171f, 4, .53f);
                P network = rotate(dir * (2.6f + 2.35f * k)) + warp * (.23f + .56f * k) + d * .004f;
                float rib = ridged(network * 1.8f + P{2, 0, 5}, 5);
                float spill = abs(fb(network * .92f, 4, .58f));
                float exposed = smooth(.045f, .31f, k);
                float cut = exposed * (.69f * gauss(spill * 4.7f) +
                                       .44f * gauss(8 * noise(network * 1.89f + warp * .19f)));
                float shield =
                    max(0.f, 1 - 1.06f * k - .054f * detail + .043f * small + .058f * noise(d * .026f)) * e.h;
                if (shield > lava) {
                    lava = shield;
                    runoff = (rib - .80f) * exposed;
                    incision = cut;
                    // Old lava tongues survive between lower, younger flutes.
                    // Vary transverse scale along the fall line. The center and
                    // ends of a flank have very little remaining channel relief.
                    P fan = rotate(dir) * (.47f * e.r * (.30f + .84f * k)) + warp * 2.4f;
                    fan = fan + d * (-.28f) + P{finger + detail, small, detail} * .45f;
                    float div = abs(fb(fan * .52f, 4, .51f));
                    float spine = ridged(fan * 1.23f + field(fan * .16f, 3) * .71f, 5);
                    rill = (.45f * (spine - .76f) - .55f * gauss(6.4f * div) + .13f * noise(fan * .29f)) *
                           smooth(.063f, .26f, k) * smooth(1.13f, .65f, k);
                }
            }
            float fold = (erosion - .64f);
            float land = min(1.f, powf(max(.00001f, coastRock) / (94 - 76 * epic), .76f));
            float glen = abs(fb(w * .049f + P{detail, .7f * finger, .39f * small}, 4, .46f));
            float root = a.rockH * (.48f * land +
                                    (.20f * fold + .18f * detail + .14f * small - .09f * gauss(4 * glen)) *
                                        smooth(0, 7, coastRock));
            float dissected = (.49f * runoff - .60f * incision + .28f * fold + .16f * small + .035f * frost +
                               .022f * escarp + .32f * rill);
            dissected *= smooth(0, .71f, lava);

            rockH = max(.02f, max(root, lava + dissected)) * smooth(-.03, 7.f - 5.9f * epic, coastRock);
            if (epic > .3f) {
                float pin = epic * (.23f + .49f * land + .26f * fold + .26f * small + .042f * gravel +
                                    .075f * fault + .12f * escarp - .165f * gauss(glen * 6));
                rockH = max(rockH, pin * smooth(-.13f, 3.2f, coastRock));
            }
            // A broad wave-cut ramp skirts the low shields. Leave the
            // harder walls of the pinch and the old northern edifice steeper.
            float ramp = (.014f + (.083f + .069f * smooth(4, 37, coastRock)) * coastRock) *
                         (.98f + .08f * small + .045f * detail);
            float broadshore = local * (1 - epic);
            float talus = .026f + coastRock * .205f;
            rockH = min(rockH, mix(talus, ramp, broadshore));
            rockH *= mix(1.f, .82f + .18f * smooth(5, 33, coastRock), broadshore);
            bed = rockH;
            float white = rockH - 3.51f + .83f * incision + .15f * small + .087f * frost + .75f * abs(p.z) +
                          .13f * stressNoise - .29f * runoff;
            white += .19f * gauss(glen * 7) + .18f * tect + .09f * detail;
            white -= .124f * local * (1 - epic) + .30f * rill;
            white += .18f * arc;
            snow = smooth(-.036, .12, white);
            float clay = .13f * tect + .29f * detail + .13f * frost + .21f * small + .34f * fold +
                         .42f * runoff - .32f * incision + .42f * rill + .18f * fault + .12f * escarp -
                         .17f * gauss(glen * 8);
            rgb = P{72, 67, 64} + P{44, 41, 38} * clay + P{7, 3, -2} * finger;
            // Wind-blown snow still occupies the sheltered gullies at the pinch.
            float vestige = epic * smooth(.01f, .38f,
                                          .71f * gauss(glen * 8) - .16f - .19f * small - .35f * fault -
                                              .47f * fold + .16f * gravel - .36f * detail + .24f * frost);
            vestige = max(vestige, arc * smooth(.72f, 1.33f,
                                                .37f * small + .54f * fold + .55f * detail + .17f * frost +
                                                    .26f * tect));
            vestige = max(vestige,
                          arc * smooth(-38, 84, iceD + 35 * small + 24 * frost) * smooth(2.3f, 1.3f, rockH));
            snow = max(snow, vestige);
            snow =
                max(snow, epic * smooth(3.2f, -1.1f, coastRock) * smooth(-.19f, .27f, small + gravel * .39f));
            rgb = mixc(rgb, mixc({247, 246, 246}, {194, 201, 215}, epic), snow);
            rough = 201 + 18 * clay;
            ground = 1;
            basalt = 1 - snow;
        }
        if (rockH < 0)
            bed = foundation;

        float crust = iceD > 0 ? smooth(-.27f, 1.14f, bed) * smooth(3, 200, iceD) : 0.f;
        if (rockH < 0 && iceD < 20)
            bed = min(bed, -.018f);
        if (rockH >= 0) {
            height = rockH + .018f * snow;
        } else {
            // Grounded streams converge at the rock. Smooth slow ice alternates
            // with oriented foliation on the fast side of the margin.
            float old = smooth(170, 1210, iceD);
            float arris = smooth(-.9f, 1.f, mtn - .68f);
            float floatH = .036f + .041f * sat(.57f + .38f * finger) + .019f * small;
            drift = clast > 0 || frozen > 0 ? 1.f : 0.f;
            floatH = mix(floatH, .009f + .003f * small, drift);
            float dome = max(0.f, bed) + .135f + .22f * arris + .064f * small;
            if (iceD < 30)
                bed = min(bed, -.036f);
            float icebase = mix(floatH, dome, crust);
            bed = min(bed, icebase - .045f);
            ground = crust;
            height = max(.002f, icebase + .31f * old + .07f * old * tect);
            P flow = rotate(w) + P{31, 9, 12} * finger + P{23, 12, 6} * tect;
            float strand = fb(P{flow.x * .006f, flow.y * .024f, flow.z * .010f}, 5);
            if (hold > .02f || local > .02f) {
                P q = w - narrow * R;
                float x = q.dot(eastN), y = q.dot(northN);
                float fj = sin(x * .0064f + 1.3f) + .7f * sin(y * .014f) + finger;
                float axis = y + .33f * x + 31 * fj + 3 * detail;
                float str = fb(P{x * .003f, axis * .033f, axis * .011f + 71}, 5);
                // Broad arcs roll into streamwise bands. Interleave narrower
                // spurs close to the shear margin and around southern headlands.
                float turns = y + .31f * x + 49 * sin(x * .0041f + 1.9f) + 21 * finger + 17 * stressNoise +
                              7 * detail + 2 * small;
                float pulse = abs(fb(P{x * .0039f, turns * .027f, 59 + turns * .002f}, 4, .56f));
                float trace = smooth(.18f, .012f, pulse);
                float broadFold = sin(turns * .063f + 3.9f * finger);
                str += .69f * broadFold - .81f * trace;
                height += .026f * (1 - epic) * (.45f * broadFold - .23f * trace);
                stress = max(stress, trace * .22f * (1 - epic) * local);
                strand = mix(strand, str, max(hold, local));
                float lee = smooth(-5, 19, y + .28f * x + 6) * smooth(79, 14, y + .29f * x + 9 * small) *
                            epic * smooth(149, 42, abs(x - 53 + 7 * detail));
                // Distended rifts end against the pinning points. Their width
                // falls to less than one local sample before the tips.
                if (anch > 0) {
                    float v = y + .34f * x + 5.4f * detail + 2.1f * small + frost * .61f + .16f * gravel;
                    float split = v - 24.f - 16.f * sin(x * .024f) - 21 * gauss((x + 52) / 33);
                    stress =
                        max(stress, anch * gauss(split / .64f) * smooth(-172, -105, x) * smooth(11, -32, x));
                    stress = max(stress, anch * gauss((v - .62f * x - 11.f) / .38f) * smooth(3, 21, x) *
                                             smooth(103, 71, x));
                }
                if (lee > 0) {
                    Cell f = fracture(x * .112f + .24f * detail + .3f * small,
                                      y * .17f + .38f * small + .23f * detail);
                    stress = max(stress, lee * smooth(.126, 0, f.edge) * smooth(-.8, .0, f.id));
                }
            }
            float thin = smooth(47, 0, iceD), stress2 = smooth(100, 0, iceD) * broken;
            stress = max(stress, stress2);
            // Sparse, low-contrast pressure folds flow down to the front. Undulations
            // stay shallow on floating ice and couple to bed relief inland.
            float band = sin(27 * strand + 5.2f * detail + 6 * finger);
            float seam = smooth(.096f, .013f, abs(.94f * strand + .13f * detail + .02f * small));
            float curd = ridged(flow * .018f, 5) - .75f;
            float flutes = (1 - .88f * epic) * (.15f * band + .75f * curd + .79f * strand - .44f * seam);
            float pleat = fb(P{flow.x * .012f, flow.y * .002f, flow.z * .007f}, 5, .51f);
            flutes += south * (.77f * pleat - .45f * seam) + .24f * old * pleat;
            height = max(.002f, height + (.012f + .016f * old + .036f * crust) * flutes - .016f * stress);
            float tint = 4 * tect + 2 * finger + 1.7f * small + frost + 4.6f * strand +
                         crust * (11 * mtn - 5) + flutes * 12.8f;
            // Different exposure ages. The compressed older surface has longer
            // wind-scoured belts, while the southern edge is cut by dark sills.
            float erosive = smooth(0.55f, 1.45f, abs(stressNoise + .4f * finger));
            float whaleback = smooth(0.35f, -.7f, p.x);
            tint += whaleback * (9 * stressNoise + 11 * tect - 18 * erosive);
            tint += 7.2f * max(local, hold) * (1 - epic) *
                    (.4f * noise(flow * .054f) + .3f * small - .92f * seam);
            tint += south * (6.6f * pleat + 7 * stressNoise - 17 * erosive);
            stress = max(stress, whaleback * smooth(-.29f, .95f, tect) *
                                     smooth(.092f, .001f, abs(pleat + .42f * tect)));
            rgb = P{180, 188, 203} + P{1, .95f, .83f} * tint +
                  P{-21, -12, -7} * (thin * .57f + stress * 2.28f) + P{18, 17, 13} * drift;
            float polished = smooth(.79f, 1.27f, .39f * detail - .52f * strand + .092f * small);
            rgb = rgb + P{-36, -22, -11} * polished;
            ice = 1;
            rough = 193 + 13 * small - 25 * polished;
            if (bed > 1.5) {
                float exposed =
                    smooth(.16f, .71f,
                           .55f * mtn + .31f * small + .34f * finger + .29f * stressNoise - .48f) *
                    smooth(1.5f, 3.1f, bed);
                rgb = mixc(rgb, P{85, 81, 79} + P{19, 18, 18} * small, exposed);
                basalt = exposed;
                ice = 1 - exposed;
            }
        }
    }
    return {height,
            bed,
            code(rgb.x),
            code(rgb.y),
            code(rgb.z),
            code(rough),
            uint8_t(liquid ? 255 : 0),
            code(ice * 255),
            code(basalt * 255),
            code(snow * 255),
            code(ground * 255),
            code(shallow * 255),
            code(drift * 255),
            code(stress * 255)};
}
int main(int argc, char **argv) {
    if (argc < 3 || (argc > 4 && argc != 7)) {
        cerr << "terrain WIDTH output_folder [threads] [eastLon latitude widthKm]\n";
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
    load((filesystem::path(out).parent_path() / "guides.txt").string());

    static_assert(sizeof(Node) == 20);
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
                    float a = 2 * PI * (x);
                    P p = tile ? (origin + (east * x + north * v) * (width / R)).unit()
                               : P{cosf(a) * cy, sinf(a) * cy, sy};
                    data[j * w + u] = samplePoint(p, (tile ? width : 2 * PI * R) / w);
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

    settle(storage, w, h, (tile ? width : 2 * PI * R) / w, tile);
    if (fwrite(storage.data(), sizeof(Node), storage.size(), fp) != storage.size())
        return 2;
    if (fclose(fp) != 0) {
        perror("surface.bin");
        return 2;
    }
}
