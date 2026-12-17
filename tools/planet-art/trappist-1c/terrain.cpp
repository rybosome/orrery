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
constexpr float PI = 3.141592654f, D = PI / 180, R = 6995, RAD = R * D;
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
enum Kind { PLAIN, CRAG, THRUST, CHALK, OCHRE };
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
        int m = max(1, int(ceilf(length / (D * (kind == THRUST ? .55f : 4.0f)))));
        for (int j = 0; j < m; j++) {
            float t0 = float(j) / m, t = float(j + 1) / m;
            P p = spline(t0), q = spline(t), mid = (p + q) * .5f, v = q - p;
            float u = mix(k.r, b.r, t0), w = mix(k.r, b.r, t);
            float bw = (max(u, w) * (kind == THRUST ? 2.0f : 1.f) + (kind == THRUST ? 1.3f
                                                                     : kind == CRAG ? 5.f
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
    unsigned char r, g, b, rough, crust, ejecta, mantle, thrust, talus, relic, young, minerals;
};
inline unsigned char tone(float a) { return (unsigned char)clamp(int(a + .5f), 0, 255); }
inline unsigned char mask(float v) { return tone(v * 255); }
inline P blend(P a, P b, float f) { return a + (b - a) * f; }
static const P hub = at(6.6, -.28), eastJ = at(96.6, 0), northJ = at(6.6, 89.72);
static const P ghost = at(3.15, -6.85), eastG = at(93.15, 0), northG = at(3.15, 83.15);
static const P west = at(-25, 16);
struct Fault {
    float range2 = 1, side = 0, width = 0;
};
#include "folds.hpp"
#include "relax.hpp"

Node surface(P p) {
    P km = p * R;
    float continent = fb(rotate(p) * 3.18f, 4, .61f), stone = fb(p * 14.7f, 5, .55f);
    float fine = fb(km * .057f, 5, .48f), grain = fb(rotate(km) * .26f, 3, .52f);
    P wr = field(km * .0037f, 6, .436f);
    float meso = fb(rotate(km) * .0092f + wr * .32f, 6, .47f);
    P displaced = (p + field(rotate(p) * 9.8f, 4) * .029f + wr * .015f).unit();
    P block = (p + wr * .008f).unit();
    float low = -100, isle = -100, chalk = -100, ochre = -100;
    Fault faults[32];
    uint32_t active = 0;
    for (int id : grid[(ix(p.x) * G + ix(p.y)) * G + ix(p.z)]) {
        const auto &a = segments[id];
        P b = p - a.center;
        if (b.dot(b) > a.range)
            continue;
        bool fault = a.kind == THRUST;
        b = (fault ? p : a.kind == CRAG ? block : displaced) - a.a;
        float t = sat(b.dot(a.v) * a.inv);
        P d = b - a.v * t;
        float dist = d.dot(d), r = a.r + a.dr * t;
        if (fault) {
            auto &f = faults[a.channel];
            if (dist < f.range2) {
                active |= 1U << a.channel;
                f = {dist, b.dot(a.across) * R, r * RAD};
            }
            continue;
        }
        float mm = r - sqrtf(dist) * (1 + dist * .0416667f + .0047f * dist * dist) / D;
        if (a.kind == PLAIN)
            low = max(low, mm);
        if (a.kind == CRAG)
            isle = max(isle, mm);
        if (a.kind == CHALK)
            chalk = max(chalk, mm);
        if (a.kind == OCHRE)
            ochre = max(ochre, mm);
    }
    float local = smooth(550, 235, (p - hub).len() * R);
    float uplands = fb(km * .0024f + wr * .42f, 5, .47f);
    float ridged = .40f - abs(fb(km * .009f + wr * .68f, 4, .48f));
    float breaks = fb(km * .012f + wr * .39f, 5, .48f);
    float powder = smooth(-5.6, 5.3, chalk + stone + .62f * meso);
    float oxide = smooth(-5.6, 4.6, ochre + 1.1f * stone + .8f * meso);
    float basins = smooth(-5.5, 4.75, low + meso * .56f);
    float native = continent * .58f + stone * .73f + .45f * uplands + .32f * meso;
    float debris = fb(rotate(km) * .034f + wr * .14f, 4, .55f);
    // Scarp fragments organize the old substrate into uneven shelves. Damage
    // is strongest near marginal collapse and least in the filled interiors.
    float shears = fb(
        P{km.y * .0062f - km.z * .003f, km.z * .0091f + km.y * .0044f, km.x * .0086f} + wr * .79f, 5, .47f);
    float shelf = 1.12f * (smooth(-.19f, .11f, shears) - .46f) +
                  .84f * (smooth(.14f, .38f, breaks) - .32f) + .66f * meso;
    float jag = .58f + 1.19f * smooth(-.65f, .88f, wr.x + uplands + .54f * meso);
    // Structural windows on either side of the neck and near the margins.
    // Exposures inherit the same tabular rock boundaries as the buried highlands.
    float relics =
        1.08f * meso + .32f * shelf + .69f * uplands + .61f * stone + .32f * breaks + .08f * fine;
    float edge = 2.84f - abs(low - 1.6f);
    float reveal = smooth(.25f, 2.04f, relics + min(0.f, edge) * .27f);
    float windows = smooth(-3.f, 2.4f, edge) * reveal;
    float anchor = isle + .62f * meso + .12f * fine + .23f * shelf + .22f * shears;
    float remnant = smooth(-.96f, .84f, anchor);
    // Low island chains occasionally penetrate thin deposits at margins.
    float fringe = windows * smooth(-.72f, .18f, stone + .64f * uplands);
    float shoulder = smooth(.24f, .91f, fringe);
    remnant = max(remnant, .57f * fringe);
    float westCap = smooth(1770, 720, (p - west).len() * R);
    float shelfFace = 1.06f * (smooth(-.22f, -.035f, uplands + .21f * shears + .35f * meso) - .5f);
    shelf += shelfFace;
    float pre = 2.18f + native + 1.05f * ridged + .15f * fine + .21f * breaks + .046f * grain -
                6.21f * basins + shelf * jag * (1 - .42f * westCap);
    pre = max(pre, (-7.48f + 9.3f * remnant) + .76f * native + .52f * meso + .13f * fine + .67f * shelf);
    pre += shoulder * 1.64f;
    // Primordial cratered surface, with independent disturbance and burial.
    auto old = impacts::sample(p.x, p.y, p.z, false);
    float bed = pre + old.km * (.85f - .13f * remnant - .12f * westCap);
    // The deposits soften the underlying landscape; deep depressions retain a trace.
    float base = -1.51f + .23f * stone + .35f * continent + .084f * uplands + .060f * meso + .019f * fine;
    float deposit = smooth(-6.7f, -.8f, low + meso * .35f);
    float thick = (base - bed);
    float cover = deposit * smooth(-.64f, .45f, thick);
    float drape = sat(.64f * basins + .25f * deposit) * smooth(1.6f, -1.35f, bed - base);
    float mantle = sat(.79f * cover + .26f * drape);
    // Unequal exposure. Older structures survive in some of the distant
    // lowlands, with islands of basement pushed through the fill.
    float distal = smooth(.54f, -.05f, p.x);
    float lost = smooth(-.78f, .24f, stone + .61f * uplands + .33f * meso) * distal;
    float h = mix(bed, base + (.184f + .26f * lost) * (bed - base) + .078f * old.km, cover);
    mantle *= 1 - .15f * lost;
    float ledge = smooth(-.16f, .073f, breaks + .25f * wr.y + .21f * shears) - .43f;
    h += ledge * (.32f + .36f * jag) * smooth(-.5f, .51f, stone + uplands + .36f * wr.y);
    h += .14f * breaks + .29f * meso + .53f * shoulder;
    // Low-standing, broken basement under thin patches of the outer blanket.
    h += .34f * ledge * basins + .21f * shelfFace * basins;
    h += .62f * smooth(-.12f, .15f, shears + .41f * meso) * smooth(2.8f, -3.f, low);
    h += .034f * grain * (1 - .76f * cover) + .12f * debris * (1 - .67f * cover);
    float gap = smooth(574, 268, (p - hub).len() * R);
    // A local blanket of impact powder smothers older high frequency relief.
    h = mix(h,
            base - .21f + .11f * breaks + .041f * debris + .085f * old.km + .028f * grain + .061f * ledge,
            gap);
    float exposed = sat(1 - mantle), relic = 0, relicFloor = 0;
    // Kilometre-scale folds, slumps and the displaced southern relic.
    Fold z = tectonics(p, km, wr, faults, active, local, meso, fine, grain);
    float relicDist = (p - ghost).len() * R;
    if (relicDist < 1400) {
        auto g = relicProfile(p, km, wr, meso, fine, z, local, relicDist);
        relic = g.rim;
        relicFloor = g.floor;
        h += g.height;
    }
    // Broad flexure limits successive uplift as deep material relaxes.
    h += z.height;
    if (h > 4.7f)
        h = 4.7f + 5.15f * tanhf((h - 4.7f) / 5.15f);
    float softened = 1 - .75f * mantle;
    float shatter = sat(z.shatter);
    float rock = max(exposed, sat(z.bare));
    // Older, material-dependent mineral provinces. Lowland color and depth
    // of cover have different boundaries. No incident or view vector here.
    float oxPattern = fb(rotate(km) * .0014f + wr * .34f, 5, .56f);
    float strata = fb(P{km.x * .0035f, km.y * .0048f, km.z * .009f - km.y * .0061f} + wr * .55f, 5);
    float parent = fb(km * .00062f + wr * .066f, 4, .61f);
    float mineral =
        sat(.45f + .25f * oxide + .15f * parent + .24f * oxPattern + .085f * meso + .062f * fine);
    float rust = smooth(.52f, .96f, mineral) * (.88f + .12f * stone);
    float ivory = sat(powder * .73f + .23f * parent + .17f * oxPattern + .17f * uplands + .09f * meso);
    float oldtone = 1 + .052f * stone + .044f * uplands + .024f * breaks + .036f * meso + .038f * strata +
                    .029f * fine + .03f * grain + .046f * continent + .027f * shelf;
    P mass = blend({130, 106, 95}, {159, 128, 102}, mineral);
    mass = mass * oldtone + P{19, 8, -10} * rust + P{18, 19, 18} * ivory;
    P light = blend({200, 169, 142}, {226, 204, 183}, ivory);
    float maturity = .026f * uplands + .024f * oxPattern + .019f * stone + .009f * strata + .017f * meso +
                     .012f * fine + .009f * grain;
    light = light * (1 + maturity) + P{5, -3, -14} * rust + P{3, 1, 0} * relicFloor;
    float western = gauss((p - at(-22, 0)).len() / .315f);
    float southeast = gauss((p - at(27, -22)).len() / .32f);
    float south = gauss((p - at(-17, -37)).len() / .29f);
    float north = gauss((p - at(4, 22)).len() / .24f);
    light = light * (1 - .111f * western - .041f * southeast + .031f * north);
    mass = mass * (1 - .116f * south + .034f * stone + .042f * strata);
    float veneer =
        sat(.49f * mantle + .32f * basins + .17f * deposit - .16f * remnant - .11f * shoulder +
            .046f * breaks + .021f * fine + .063f * shears + .042f * shelf + .014f * ledge - .17f * lost);
    veneer = mix(veneer, smooth(.08f, .96f, veneer), .53f);
    veneer = mix(veneer, .96f, local * .73f);
    P col = blend(mass, light, veneer);
    col = blend(col, P{130, 103, 85} * (1 + .086f * meso + .054f * fine),
                smooth(.41f, .98f, remnant) * .34f * (1 - local));
    float uplift = old.rim + .4f * old.uplift;
    col = col * (1 + softened * (.046f * uplift - .059f * old.floor + .026f * old.ejecta));
    col = blend(col, P{229, 203, 172} * (1 + .045f * meso + .043f * fine), relic * .51f);
    col = blend(col, P{110, 88, 72} * (1 + .093f * strata + .091f * fine + .074f * grain),
                sat(z.layer) * .93f);
    col = blend(col, P{86, 68, 61} * (oldtone + .044f * grain) + P{12, 7, 1} * rust, sat(z.bare));
    col = blend(col, P{184, 154, 131} * (1 + .054f * debris + .046f * grain), z.apron * .32f);
    col = blend(col, P{227, 197, 168} * (1 + .063f * breaks), z.cap * .79f);
    col = col * (1 - .125f * shatter + .061f * debris * z.bare);
    // Young excavations interrupt both the cover and the younger steps.
    auto fresh = impacts::sample(p.x, p.y, p.z, true);
    float crater = fresh.rim + .5f * fresh.uplift;
    float lightE = sat(fresh.ejecta + .84f * fresh.rays);
    h += fresh.km * (.92f - .17f * mantle - .18f * local);
    col = col * (1 + .071f * crater - fresh.floor * (.114f + .105f * mantle + .099f * meso));
    col = blend(col, {237, 219, 193}, lightE * .75f);
    float youngest = sat(fresh.floor + crater + fresh.ejecta);
    if (local > 0)
        cutNotch(h, col, p, grain, fine, youngest, lightE);
    float rough = .835f + .069f * rock + .045f * strata + .038f * grain + .046f * shatter - .074f * lightE -
                  .098f * powder * mantle;
    return {h,           tone(col.x),    tone(col.y),  tone(col.z),  mask(rough),
            mask(rock),  mask(lightE),   mask(mantle), mask(z.bare), mask(z.apron),
            mask(relic), mask(youngest), mask(mineral)};
}
#ifdef DETAILED_INSET
#include "fragments.hpp"
#endif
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
#ifdef DETAILED_INSET
    if (!tile || width/w > .12f) return 3;
    fragments::init();
#endif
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
#ifdef DETAILED_INSET
                    fragments::refine(data[j * w + u],p);
#endif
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
