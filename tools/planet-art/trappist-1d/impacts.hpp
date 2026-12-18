#pragma once
// TRAPPIST-1 d – overlapping impact landforms. No raster inputs.
// Coordinates are unit chord vectors. km is relative elevation on a 5026 km
// sphere. Other outputs are independent material masks, never illumination.
// Build the two immutable catalogues with init() before launching workers.
#include <algorithm>
#include <cmath>
#include <cstdint>
#include <vector>
#include <mutex>

namespace impacts {
struct Result {
    float km = 0, rim = 0, ejecta = 0, rays = 0, floor = 0, uplift = 0;
};
namespace detail {
using U = std::uint32_t;
constexpr float R = 5026.f, tau = 6.283185307179586f;
struct V {
    float x, y, z;
    V operator+(V b) const { return {x + b.x, y + b.y, z + b.z}; }
    V operator-(V b) const { return {x - b.x, y - b.y, z - b.z}; }
    V operator*(float f) const { return {x * f, y * f, z * f}; }
};
inline float dot(V a, V b) { return a.x * b.x + a.y * b.y + a.z * b.z; }
inline float len2(V a) { return dot(a, a); }
inline V unit(V a) { return a * (1.f / std::sqrt(len2(a))); }
inline V cross(V a, V b) { return {a.y * b.z - a.z * b.y, a.z * b.x - a.x * b.z, a.x * b.y - a.y * b.x}; }
inline V geo(float lon, float lat) {
    lon *= tau / 360;
    lat *= tau / 360;
    return {std::cos(lon) * std::cos(lat), std::sin(lon) * std::cos(lat), std::sin(lat)};
}
inline float sat(float a) { return std::max(0.f, std::min(a, 1.f)); }
inline float mix(float a, float b, float f) { return a + (b - a) * f; }
inline float smooth(float a) {
    a = sat(a);
    return a * a * (3.f - 2.f * a);
}
inline float curve(float a, float b, float f) { return smooth((f - a) / (b - a)); }
inline float sq(float f) { return f * f; }
inline U scramble(U x) {
    x ^= x >> 16;
    x *= 0x7feb352du;
    x ^= x >> 15;
    x *= 0x846ca68bu;
    x ^= x >> 16;
    return x;
}
inline float rnd(U x) { return float(scramble(x) >> 8) * (1.f / 16777216.f); }
struct Run {
    U key;
    float next() { return rnd(key += 0x9e3779b9u); }
    V location() {
        float z = 2.f * next() - 1.f, a = tau * next(), r = std::sqrt(1.f - z * z);
        return {r * std::cos(a), r * std::sin(a), z};
    }
};
// Continuous local coordinates in the crater's own tangent plane, not UVs.
inline float grit(float x, float y, U seed) {
    const int i = int(std::floor(x)), j = int(std::floor(y));
    constexpr U xs = 0x6c8e9cf5u, ys = 0x9e3779b9u;
    U p = seed + U(i) * xs + U(j) * ys;
    float u = smooth(x - i), v = smooth(y - j);
    return 2.f * mix(mix(rnd(p), rnd(p + xs), u), mix(rnd(p + ys), rnd(p + ys + xs), u), v) - 1.f;
}
struct Impact {
    V c, e, n;
    float inv, reach2; // inverse crater radius in sphere units, squared cap
    float fresh, depth, rimHt, shape, wall, elliptic;
    float plume, span, burial;
    U key;
};
inline Impact make(V p, float radius, float f, U seed, float plume = 0) {
    V e = unit(cross(std::abs(p.z) < .95f ? V{0, 0, 1} : V{0, 1, 0}, p));
    V n = cross(p, e);
    float a = tau * rnd(seed), s = std::sin(a), c = std::cos(a);
    float large = curve(9.f, 68.f, radius);
    // Slump progressively limits the depth of complex craters.
    float depth = (.147f * radius / std::pow(1.f + .025f * radius, .81f)) * (.21f + .84f * f) *
                  (.84f + .28f * rnd(seed + 1));
    float rimHt = (.045f * radius / std::pow(1.f + .032f * radius, .87f)) * (.35f + .72f * f) *
                  (.8f + .4f * rnd(seed + 2));
    float basin = curve(118.f, 416.f, radius);
    depth *= 1.f + .47f * basin;
    rimHt *= 1.f + 1.73f * basin + .23f * large;
    float wall = (.69f - .43f * large - .143f * curve(91, 410, radius)) * (1.14f - .23f * f) +
                 .052f * (rnd(seed + 3) - .5f);
    float span = plume > 0 ? std::min(3100.f / radius, 12.f + 24.f * plume) : 0.f;
    // A weathered rim need not retain a distinct bowl. Infilling and wall
    // failure depend on two separate histories, one local and one angular.
    float burial = curve(.79f, .18f, f) * (.27f + .73f * curve(.12f, .84f, rnd(seed + 673)));
    float inv = R / radius;
    return {p,
            (e * c + n * s) * inv,
            (n * c - e * s) * inv,
            inv,
            sq(std::max(2.f, span) / inv),
            f,
            depth,
            rimHt,
            large,
            wall,
            (.013f + .065f * rnd(seed + 4)) * (.53f + .47f * large),
            plume,
            span,
            burial,
            seed};
}

// Each active ray family is a set of unequal ballistic fans with a broken,
// narrow central filament and a diffuse halo. Use cyclic bins and great-circle
// bearing so no angular or longitude seam crosses a ray.
inline float family(float turn, float dist, float radial, U seed, int count, float width) {
    float u = turn * count;
    int b = int(std::floor(u));
    float a = u - b;
    U k = seed + U((b + count) % count) * 1459u;
    float q = rnd(k), offset = .27f + .46f * rnd(k + 1);
    float feather = grit(a * 7.f, radial * .41f, k + 16);
    float x = std::abs(a - offset - .018f * feather) /
              ((.46f + .54f * rnd(k + 2)) * width * (.88f + .12f * feather));
    float end = .35f + .65f * rnd(k + 3);
    float w = (.062f + .938f * sq(q)) * (1.f - curve(.32f * end, end, dist));
    float grain = grit(a * 34.f, radial * .92f, k + 97);
    return w * (.73f * sq(sat(1.f - x * x)) + .27f * sq(sat(1.f - 5.f * x * x))) *
           (.96f + .55f * grain + .38f * feather);
}
inline float rays(const Impact &h, float u, float v, float q) {
    if (q >= h.span || q < .68f)
        return 0.f;
    float t = std::atan2(v, u) / tau + .5f;
    float d = q / h.span;
    float mottling = grit(1.3f * u, 1.3f * v, h.key + 68);
    float lobes = grit(2.65f * u / q, 2.65f * v / q, h.key + 182);
    float pockets = grit(.61f * u, .61f * v, h.key + 164) + .52f * grit(4.1f * u, 4.1f * v, h.key + 174);
    float veer = .0018f * grit(.45f * u, .45f * v, h.key + 145) + .00061f * mottling;
    // Adjacent spalls leave displaced fan origins, not a star of perfectly
    // concurrent lines. Uneven clumps of secondary deposits fade into dust.
    float a = family(t + veer + .034f / q, d, q, h.key + 76, 13, .252f);
    float b = family(t + .275f - veer - .052f / q, d, q, h.key + 83, 26, .247f);
    float c = family(t + .142f + veer + .02f / q, d, q, h.key + 91, 47, .228f);
    float halo = .37f / (1.f + sq((q - 1.f) / 2.6f)) + .055f * (1.f - curve(.05f, .67f, d));
    float fan = (.21f + 1.12f * curve(-.75f, .58f, lobes)) * (.8f + .58f * pockets);
    float intensity = halo + (.95f * a + .89f * b + .51f * c) * fan / (1.f + .064f * q);
    return sat(h.plume * curve(.68f, 1.f, q) * (1.f - curve(.93f, 1.f, d)) * intensity *
               (1.f + .58f * mottling));
}
inline void apply(Result &out, const Impact &h, V p) {
    V d = p - h.c;
    float r2 = len2(d);
    if (r2 >= h.reach2)
        return;
    float q = std::sqrt(r2) * h.inv;
    float u = dot(d, h.e), v = dot(d, h.n);
    if (h.plume > 0)
        out.rays = std::max(out.rays, rays(h, u, v, q));
    if (q >= 2.f)
        return;
    const float fresh = h.fresh, age = 1.f - fresh, large = h.shape;
    U k = h.key;
    float basin = curve(119.f, 447.f, R / h.inv);
    float shoulders = grit(3.3f * u, 3.3f * v, k + 50);
    float debris = grit(11.6f * u, 11.6f * v, k + 52);
    float blocks = large * grit(32.f * u, 32.f * v, k + 54);
    // Irregular collapse shifts the rim and the terrace scars together.
    float rubble = basin > 0 ? grit(88.f * u, 88.f * v, k + 342) * basin : 0.f;
    float r = q * (1.f + h.elliptic * ((u * u - v * v) / (q * q + .03f)) +
                   (shoulders * .044f + debris * .015f + blocks * .006f + rubble * .0038f) *
                       (.52f + .52f * large + .46f * age));
    float attrition = grit(5.9f * u, 5.9f * v, k + 57);
    float loss = h.burial;
    float weak = grit(1.88f * u, 1.88f * v, k + 116) + .31f * shoulders + .125f * debris;
    float collapse = curve(-.29f, .33f, weak) * sat(loss * 1.18f + .58f * age * large);
    float damage = sat(1.f - (.17f + .92f * age) * curve(-.32f, .59f, attrition));
    float failure = damage * (.87f + .25f * debris + .15f * blocks + .12f * rubble);
    float width = h.wall * (1.f + .23f * shoulders + .11f * attrition + .23f * loss + .32f * collapse);
    float t = sat((1.f - r) / width);
    float bowl = mix(t * (2.f - t), smooth(t), large);
    if (large > 0 && t > 0 && t < 1) {
        // Interior blocks settle along a few larger slip planes.
        float j = grit(9.f * u, 9.f * v, k + 61);
        float f = t * (3.f + 2.f * rnd(k + 32)) + .29f * j + .15f * blocks;
        f -= std::floor(f);
        bowl += .19f * large * fresh * (curve(.25f, .75f, f) - f) * 4.f * t * (1.f - t);
    }
    float inner = curve(.62f, 1.f, 1.f - t);
    float outside = std::max(r - 1.f, 0.f);
    float talus = std::max(.038f, .15f + .085f * age + .045f * shoulders - .05f * large - .077f * basin);
    float apron =
        (1.f - curve(1.35f, 1.74f, r)) * (1.f - curve(1.9f, 2.f, q)) / (1.f + sq(outside / talus));
    float summit = (.42f * (1.f - bowl) + .58f * inner) * apron;
    float floor = curve(.52f, 1.f, t);
    float peak = 0;
    if (large > 0 && r < .56f) {
        float radial = std::sqrt(sq(u - .084f * shoulders) + sq(v + .098f * debris));
        float ring = curve(163.f, 404.f, R / h.inv);
        peak = large * sq(sat(1.f - sq((radial - .29f * ring + .05f * debris) / (.24f - .14f * ring))));
        peak *= sat(.50f + .67f * shoulders + .53f * debris + .47f * blocks) *
                curve(.05f, .80f, rnd(k + 236)) * (1.f - curve(.46f, .56f, r));
    }
    float wallBreak = curve(.12f, .80f, t) * (1.f - floor);
    float km = -h.depth * bowl + h.rimHt * summit * failure;
    // Broad ancient scarps break into talus aprons at their feet. The
    // discontinuous second ledge traces only the less disrupted sectors.
    if (basin > 0 && r > .62f && r < 1.29f) {
        float terrace = sq(sat(1.f - sq((r - .917f - .026f * attrition - .012f * blocks) / .057f)));
        float scarps = (1.f - curve(.01f, .17f, std::abs(1.f - r))) * (.21f * rubble + .19f * blocks);
        km += basin * h.rimHt * (scarps + .51f * terrace * (.64f + .58f * debris));
    }
    km += h.depth * (peak * (.27f + .55f * fresh) + (.066f * debris + .04f * blocks) * wallBreak +
                     .035f * shoulders * floor);
    float shallow = 1.f - .79f * loss;
    float remnant = (1.f - .91f * collapse) * (.97f - .27f * loss);
    km *= mix(shallow, remnant, curve(.51f, .96f, r));
    float mask = (1.f - curve(.78f, 1.21f, r)) * (.60f + .39f * fresh) * (1.f - .27f * collapse);
    // New excavation replaces older small-scale relief. A small crater on
    // the floor of a basin still starts at the basin's lower elevation.
    float cut = h.depth * 1.22f;
    out.km += km - mask * std::clamp(out.km, -cut, cut);
    float outsideRim = 1.f - curve(.007f, .13f + .09f * age - .124f * basin, outside);
    float rim = outsideRim * (1.f - curve(.08f, .45f, t)) * failure *
                (.4f + .60f * fresh + .72f * basin + .12f * large) * remnant;
    float apronTone = curve(.6f, .97f, r) * (1.f - curve(1.04f, 1.77f, r));
    float ejecta = apronTone * sq(fresh) * sat(.60f + .45f * shoulders + .43f * debris + .32f * blocks);
    float keep = 1.f - mask;
    out.rim = std::max(out.rim * keep, sat(rim));
    out.ejecta = std::max(out.ejecta * keep, ejecta);
    float dust = sat(shallow * (1.f - .51f * collapse) + .19f * shoulders);
    out.floor = std::max(out.floor * keep, sat(floor * dust * (1.f - peak) *
                                               (.46f + .54f * fresh + .21f * basin + .092f * debris)));
    out.uplift = std::max(out.uplift * keep, peak * shallow);
    if (h.plume == 0)
        out.rays *= keep;
}

// The cube projection is only an acceleration structure. A conservative cap
// is indexed on every face it intersects. Evaluation always uses chord-space.
// A 512-cell face gives a 28 km maximum footprint independent of map size.
struct Catalogue {
    static constexpr int N = 512, face = N * N;
    std::vector<Impact> list;
    std::vector<U> starts, ids;
    static inline int bin(float x) { return std::clamp(int((x + 1.f) * (N * .5f)), 0, N - 1); }
    static inline int index(V p) {
        float x = std::abs(p.x), y = std::abs(p.y), z = std::abs(p.z);
        if (x >= y && x >= z)
            return (p.x < 0) * face + bin(p.y / x) + N * bin(p.z / x);
        if (y >= z)
            return (2 + (p.y < 0)) * face + bin(p.z / y) + N * bin(p.x / y);
        return (4 + (p.z < 0)) * face + bin(p.x / z) + N * bin(p.y / z);
    }
    template <class Fn> static void tiles(const Impact &h, Fn emit) {
        float reach = std::sqrt(h.reach2) + 2e-6f;
        float cv[] = {h.c.x, h.c.y, h.c.z, h.c.x, h.c.y};
        for (int f = 0; f < 6; ++f) {
            int axis = f / 2;
            float d = (f % 2 ? -1.f : 1.f) * cv[axis], a = cv[axis + 1], b = cv[axis + 2];
            if (d + reach < .57734f || std::max(std::abs(a), std::abs(b)) > d + 2.f * reach)
                continue;
            // For a true intersection |face coordinate - center/d| <= 2*reach/d.
            int il = bin((a - 2 * reach) / d), ir = bin((a + 2 * reach) / d);
            int jl = bin((b - 2 * reach) / d), jr = bin((b + 2 * reach) / d);
            for (int j = jl; j <= jr; ++j)
                for (int i = il; i <= ir; ++i) {
                    float u = (2.f * i + 1.f) / N - 1.f, v = (2.f * j + 1.f) / N - 1.f;
                    float inv = 1.f / std::sqrt(1.f + u * u + v * v);
                    float chord = sq(inv - d) + sq(u * inv - a) + sq(v * inv - b);
                    if (chord <= sq(reach + 1.415f / N))
                        emit(f * face + N * j + i);
                }
        }
    }
    void build() {
        std::stable_sort(list.begin(), list.end(),
                         [](const Impact &a, const Impact &b) { return a.fresh < b.fresh; });
        starts.assign(6 * face + 1, 0);
        for (const auto &h : list)
            tiles(h, [&](int tile) { ++starts[tile + 1]; });
        for (int i = 0; i < 6 * face; ++i)
            starts[i + 1] += starts[i];
        ids.resize(starts.back());
        auto cursor = starts;
        for (U j = 0; j < list.size(); ++j)
            tiles(list[j], [&](int tile) { ids[cursor[tile]++] = j; });
    }
    inline Result query(V p) const {
        int tile = index(p);
        Result out{};
        for (U i = starts[tile]; i < starts[tile + 1]; ++i)
            apply(out, list[ids[i]], p);
        return out;
    }
};
inline Catalogue erased, recent;
inline std::once_flag prepared;

// Dated catalogue. Preflood basins and old ghost rims are submerged according
// to the local floor. The broken rim and bronze impact have separate profiles.
inline void layout() {
    struct Scar {float east,lat,r,retention,ray;};
    U key = 2611617;
    for(auto h : std::initializer_list<Scar>{
      {-16.3,10.4,156,.43,0},{-11,29,224,.31,0},{-.4,21.3,152,.48,0},{4,14,114,.48,0},
      {-14,16,268,.28,0},{-5,-4,383,.24,0},{11.5,-11.8,147,.47,0},{2,-26,221,.49,0},
      {21.3,14.2,178,.31,0},{28,-5,227,.36,0},{25,24,228,.5,0},{14,-29,266,.27,0},
      {-36,-10,446,.26,0},{-52,23,360,.41,0},{-38,-38,312,.37,0},{-9,-56,404,.51,0},
      {35,55,454,.51,0},{49,14,229,.33,0},{-8,55,422,.38,0},{61,32,513,.51,0},
      {39,-32,443,.46,0},{57,-39,230,.52,0},{67,11,440,.38,0},{80,27,226,.65,0},
      {127,34,597,.59,0},{132,31,168,.68,0},{170,39,465,.51,0},{-144,41,374,.6,0},
      {-113,12,740,.44,0},{-110,6,190,.43,0},{-143,-3,382,.51,0},{-125,-42,512,.37,0},
      {142,-20,810,.56,0},{153,-26,493,.51,0},{174,-39,455,.68,0},{-171,28,560,.44,0},
      {12,-74,412,.57,0},{76,-53,519,.31,0},{109,-25,387,.48,0},{124,-46,476,.42,0},
      {148,60,548,.38,0},{-86,39,472,.53,0},{-92,21,243,.42,0},{-69,-39,382,.54,0},
      {15.16,7.32,31,.74,0},{21.25,7.12,21,.8,0},{17.78,5.97,9,.58,0},{16.89,3.64,15,.56,0},
      {18.2,3.66,28,.4,0},{12.24,3.79,48,.41,0},{20.8,1.4,61,.53,0}})
        erased.list.push_back(make(geo(h.east,h.lat),h.r,h.retention,++key,h.ray));
    for(auto h : std::initializer_list<Scar>{
      {15.47,28.21,106,.71,0},{-24.9,17,121,.68,0},{-21,24.1,48,.85,0},
      {-18.1,7.8,98,.69,0},{-14,.2,49,.89,0},{-27,-12.5,88,.69,0},{-19,-15,68,.68,0},
      {-34,1.5,54,.78,0},{-40,-26,89,.66,0},{-29.5,-27,67,.68,0},{-2.8,-35.7,33,.89,.06},
      {6.95,-16.47,77,.61,0},{-2.2,-11.3,46,.66,0},{29.2,27.9,66,.91,.13},{32.55,26.9,49,.97,.13},
      {30.72,-5.9,76,.72,0},{42.3,11.4,84,.78,0},{44.51,-11.4,47,.77,0},
      {21.9,-11.38,57,.84,0},{-5.6,-46,57,.81,0},{-23,39.2,61,.76,0},{19.4,49.6,89,.58,0},
      {-88,-33,161,.67,0},{115,48,90,.87,.51},{174,-13,164,.67,0},{-158,8,153,.81,.3},
      {-150,17,86,.76,0},{134,15,91,.79,.26},{105,-57,79,.81,0},{112,-31,201,.64,0},
      {-124,-31,103,.61,0},{-175,-60,91,.75,.24},{58,-8,87,.82,.28},{-78,2,133,.87,.21},
      {19.83,2.04,4.3,.87,.12},{16.71,6.3,6,.73,0},{18.04,4.89,5,.8,0}})
        recent.list.push_back(make(geo(h.east,h.lat),h.r,h.retention,++key,h.ray));
    const V place = geo(16.92f,4.69f), west = geo(10.29f,35.63f), relic = geo(13.7f,-5.3f);
    struct Bin {
        float minrad;
        int old, young;
    };
    const Bin bins[] = {{334,25,0},{164,108,2},{81,408,12},{42,2050,59},
                         {20,7440,268},{10,24100,1270},{5,84800,4660},{2.5,201000,11900}};
    for (int young = 0; young < 2; ++young) {
        auto &cat = young ? recent : erased;
        cat.list.reserve(young ? 99000 : 690000);
        for (auto bin : bins) {
            Run run{U(4567481 + int(bin.minrad * 649) * 4987 + 814271 * young)};
            for (int j = 0; j < (young ? bin.young : bin.old); ++j) {
                V p = run.location();
                float r = bin.minrad / std::sqrt(1 - .75f * run.next());
                float f = young ? .41f + .58f * run.next() : (.12f + .74f * run.next()) / (1 + .0014f * r);
                if (p.x > .55f && r > (young ? 30 : 167))
                    continue;
                if (len2(p - place) < sq((650 + 1.7f * r) / R) && r > (young ? 6.5f : 22.f))
                    continue;
                if (len2(p - west) < sq((732 + 1.4f * r) / R) && r > (young ? 8 : 108))
                    continue;
                if (len2(p - relic) < sq((600 + r) / R) && r > (young ? 11 : 85))
                    continue;
                float ray = young && f > .93f && r > 11 && run.next() < .21f ? .15f + .21f * run.next() : 0;
                cat.list.push_back(make(p, r, f, run.key ^ 0x861e129, ray));
                if (r > 16 && r < 128 && f > .58f && run.next() < .38f) {
                    V dir = unit(cross(p, run.location())), side = cross(p, dir);
                    int n = 3 + int(12 * run.next());
                    float a = 1.68f + run.next(), bend = run.next() * .25f - .125f;
                    for (int m = 0; m < n; ++m) {
                        a += .14f + .38f * run.next();
                        V q = unit(p + dir * (r * a / R) +
                                   side * ((bend * a + .28f * (run.next() - .5f)) * r / R));
                        float b = (.044f + .09f * run.next()) * r;
                        if (b > 1.8f)
                            cat.list.push_back(make(q, b, .78f * f, run.key));
                    }
                }
            }
        }
        // Smaller, geographically localized secondaries with a soft
        // cutoff outside each footprint. Also present in the global model.
        auto swarm = [&](V anchor, float extent, float lower, int n, U seed) {
            Run run{seed};
            V e = unit(cross({0, 0, 1}, anchor)), u = cross(anchor, e);
            for (int j = 0; j < n; j++) {
                float d = std::sqrt(run.next()) * extent, a = run.next() * tau;
                if (run.next() < curve(extent * .64f, extent, d))
                    continue;
                V p = unit(anchor + (e * std::cos(a) + u * std::sin(a)) * (d / R));
                float radius = lower / std::sqrt(1 - .986f * run.next());
                float f = (young ? .48f : .14f) + run.next() * (young ? .49f : .56f);
                float rays = young && radius > 1 && run.next() < .08f ? .44f : 0;
                cat.list.push_back(make(p, radius, f, run.key, rays));
            }
        };
        swarm(place, 1030, .65, young ? 4300 : 43100, 4232432 + young);
        swarm(place, 440, .24, young ? 3200 : 24800, 76191 + young);
        swarm(west, 1190, .61, young ? 5400 : 29600, 20678 + young);
        swarm(geo(8.03f,35.28f), 403, .30f, young ? 2800 : 9000, 103817 + young);
        // Fine secondaries concentrated at two sites. The fade is in physical km.
        swarm(geo(16.48f,5.32f),232,.073,young?3900:24800,5573+young);
        swarm(geo(14.f,1.54f),209,.066,young?3400:26200,10430+young);
        swarm(geo(8.36f,35.94f),106,.74,young?280:126,49732+young);
        swarm(geo(8.13f,35.47f),49,.42,young?169:106,92210+young);
        cat.build();
    }
}
} // namespace detail
inline void init() { std::call_once(detail::prepared, detail::layout); }
inline Result sample(float x, float y, float z, bool young) {
    return (young ? detail::recent : detail::erased).query({x, y, z});
}
// Optional manual crater. The center and query point must be unit vectors.
// Freshness varies from 0 (almost obliterated) to 1 (unweathered).
inline void stamp(Result &out, float x, float y, float z, float cx, float cy, float cz, float radiusKm,
                  float freshness, std::uint32_t seed, float rayStrength = 0.f) {
    auto h = detail::make({cx, cy, cz}, radiusKm, freshness, seed, rayStrength);
    detail::apply(out, h, {x, y, z});
}
} // namespace impacts
