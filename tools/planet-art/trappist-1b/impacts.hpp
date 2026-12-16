#pragma once
// TRAPPIST-1 b – overlapping impact landforms. No raster inputs.
// Coordinates are unit chord vectors. km is relative elevation on a 7119 km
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
constexpr float R = 7119.f, tau = 6.283185307179586f;
struct V {
    float x, y, z;
    V operator+(V b) const { return {x + b.x, y + b.y, z + b.z}; }
    V operator-(V b) const { return {x - b.x, y - b.y, z - b.z}; }
    V operator*(float f) const { return {x * f, y * f, z * f}; }
};
inline float dot(V a, V b) { return a.x * b.x + a.y * b.y + a.z * b.z; }
inline float len2(V a) { return dot(a, a); }
inline V unit(V a) { return a * (1.f / std::sqrt(len2(a))); }
inline V cross(V a, V b) {
    return {a.y * b.z - a.z * b.y, a.z * b.x - a.x * b.z, a.x * b.y - a.y * b.x};
}
inline V geo(float lon, float lat) {
    lon *= tau / 360;
    lat *= tau / 360;
    return {std::cos(lon) * std::cos(lat), std::sin(lon) * std::cos(lat), std::sin(lat)};
}
// Invert the perspective projection at the reference viewing distance.
// Only hand-marked landmark locations use screen space. All profiles are 3-D.
inline V mark(float i, float j) {
    constexpr float D = 4.3f;
    float u = (i - 615.f) / 572.f, v = (627.f - j) / 572.f;
    float k = std::sqrt(D * D - 1.f) / (D + std::sqrt(std::max(0.f, 1.f - u * u - v * v)));
    return unit({D - k * std::sqrt(D * D - 1.f), u * k, v * k});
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
            (.009f + .053f * rnd(seed + 4)) * (.53f + .47f * large),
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

inline void layout() {
    // Coordinates of major depressions and later superposed scars. Several
    // intentionally overlap, e.g. the pair east of the southern ray source.
    struct Mark {
        float x, y, r, f, a;
    };
    const Mark pre[] = {{496, 198, 753, .44f, 0},  {429, 181, 314, .53f, 0},  {348, 348, 718, .285f, 0},
                        {613, 105, 497, .31f, 0},  {580, 132, 189, .53f, 0},  {312, 301, 203, .47f, 0},
                        {957, 739, 662, .43f, 0},  {865, 772, 529, .44f, 0},  {979, 985, 632, .39f, 0},
                        {861, 1010, 694, .32f, 0}, {528, 965, 514, .32f, 0},  {565, 832, 236, .48f, 0},
                        {652, 817, 289, .23f, 0},  {883, 846, 145, .28f, 0},  {1073, 669, 125, .38f, 0},
                        {418, 925, 226, .65f, 0},  {1039, 844, 180, .45f, 0}, {525, 1081, 188, .51f, 0},
                        {312, 902, 459, .19f, 0},  {391, 845, 283, .43f, 0},  {632, 175, 124, .54f, 0}};
    const Mark post[] = {
        {665, 1028, 69, .99f, .91f}, {758, 694, 111, .88f, 0},     {732, 400, 53, .72f, 0},
        {849, 510, 40, .52f, 0},     {351, 572, 35, .83f, 0},      {1073, 726, 47, .98f, 1.07f},
        {1129, 582, 69, .78f, 0},    {1081, 892, 116, .90f, .33f}, {755, 119, 28, .95f, .64f},
        {563, 165, 31, .62f, 0},     {747, 965, 36, .97f, .90f},   {665, 909, 24, .81f, 0}};
    U key = 94721;
    for (auto h : pre)
        erased.list.push_back(make(mark(h.x, h.y), h.r, h.f, ++key, h.a));
    for (auto h : post)
        recent.list.push_back(make(mark(h.x, h.y), h.r, h.f, ++key, h.a));
    const Mark farside[] = {
        {119, 47, 755, .22f, 0},    {116, 42, 406, .46f, 0},   {116, 41, 143, .75f, 0},
        {-169, -8, 862, .11f, 0},   {-162, -12, 544, .23f, 0}, {-161, -14, 282, .48f, 0},
        {-128, 43, 599, .34f, 0},   {-115, 40, 403, .27f, 0},  {-109, 53, 335, .60f, 0},
        {-84, -37, 750, .28f, 0},   {-94, -41, 245, .70f, 0},  {91, -55, 508, .39f, 0},
        {169, 14, 108, .97f, .54f}, {-82, 31, 53, .96f, .58f}, {-135, -62, 66, .97f, .61f},
        {94, -9, 64, .96f, .61f},   {138, -32, 182, .86f, 0},  {76, 73, 44, .94f, .53f}};
    for (auto h : farside)
        (h.f > .8f ? recent : erased).list.push_back(make(geo(h.x, h.y), h.r, h.f, ++key, h.a));
    const Mark scars[] = {{793, 874, 723, .17f, 0}, {1029, 830, 526, .26f, 0}, {958, 864, 236, .56f, 0},
                          {793, 928, 243, .43f, 0}, {891, 972, 368, .34f, 0},  {864, 903, 132, .65f, 0},
                          {566, 945, 171, .58f, 0}, {576, 1157, 434, .32f, 0}, {392, 991, 227, .51f, 0},
                          {621, 866, 159, .61f, 0}, {703, 797, 122, .37f, 0},  {966, 808, 110, .55f, 0},
                          {734, 132, 452, .23f, 0}, {621, 166, 259, .35f, 0},  {527, 194, 162, .56f, 0},
                          {442, 250, 238, .45f, 0}, {498, 324, 194, .42f, 0},  {403, 369, 233, .48f, 0},
                          {317, 393, 136, .26f, 0}, {254, 325, 138, .56f, 0},  {269, 911, 252, .43f, 0}};
    for (auto h : scars)
        erased.list.push_back(make(mark(h.x, h.y), h.r, h.f, ++key));
    struct Bin {
        float minrad;
        int oldCount, newCount;
    };
    const Bin sizes[] = {{384, 61, 0},     {192, 228, 0},     {96, 745, 8},      {48, 2730, 53},
                         {24, 11950, 181}, {12, 52400, 1290}, {6, 163000, 5200}, {3, 309000, 13400}};
    V patch = geo(-7, 13);
    for (int young = 0; young <= 1; ++young) {
        auto &cat = young ? recent : erased;
        cat.list.reserve(young ? 32000 : 625000);
        for (const auto &bin : sizes) {
            Run random{U(0x9ad31f2au + int(bin.minrad) * 15917 + young * 74184)};
            for (int j = 0; j < (young ? bin.newCount : bin.oldCount); ++j) {
                V p = random.location();
                // Each octave follows a cumulative D^-2 distribution.
                float r = bin.minrad / std::sqrt(1.f - .75f * random.next());
                float f = random.next();
                f = young ? .43f + .51f * f : (.09f + .79f * f) / (1.f + .0016f * r);
                if (!young && p.x > .56f && r > 230)
                    continue;
                if (young && p.x > .44f && r > 65)
                    continue;
                if (young && len2(p - patch) < sq((310 + 2.f * r) / R) && r > 9)
                    continue;
                if (!young && len2(p - patch) < sq((90 + r) / R) && r > 78)
                    continue;
                float plume = young && r > 13.f && f > .89f && random.next() < .18f
                                  ? .22f + .28f * random.next()
                                  : 0.f;
                auto event = make(p, r, f, random.key ^ 0xeaeb4d23u, plume);
                if (!young && len2(p - patch) < sq(540.f / R)) {
                    float near = 1.f - curve(315.f, 540.f, R * std::sqrt(len2(p - patch)));
                    event.burial =
                        mix(event.burial, .95f, near * curve(.22f, .77f, rnd(random.key + 1262)));
                }
                cat.list.push_back(event);
                // Oblique clusters of small secondary craters are most common
                // outside the fresher medium-sized pre-flood scars.
                if (r > 26 && r < 147 && f > .54f && random.next() < .34f) {
                    V line = unit(cross(p, random.location())), side = cross(line, p);
                    float sx = 1.55f + .9f * random.next(), rn = r * .13f;
                    int n = 4 + int(14 * random.next());
                    for (int b = 0; b < n; ++b) {
                        sx += .12f + .37f * random.next();
                        V pt = unit(p + line * (r * sx / R) +
                                    side * ((random.next() - .5f) * r * .26f / R));
                        float sr = rn * (.45f + random.next());
                        if (sr > 2.2f)
                            cat.list.push_back(make(pt, sr, f * .8f, random.key));
                    }
                }
            }
        }
        // A regional swarm fills the sub-3-km scales resolved at the breach.
        // Taper its density to zero well before the patch boundary. These
        // impacts exist in world space equally in the tile and the atlas.
        V east = geo(83, 0), north = geo(-7, 103);
        Run local{U(0x169bf337 + young)};
        for (int b = 0; b < (young ? 3150 : 25300); ++b) {
            float dist = std::sqrt(local.next()) * 558.f, a = local.next() * tau;
            if (local.next() < curve(293.f, 558.f, dist))
                continue;
            V p = unit(patch + (east * std::cos(a) + north * std::sin(a)) * (dist / R));
            float radius = .52f / std::sqrt(1.f - .968f * local.next());
            float f = .14f + .74f * local.next() + .09f * young;
            cat.list.push_back(make(p, radius, f, local.key));
        }
        if (!young) {
            // Superposed wall disruptions and surviving scarps on the inlet.
            for (auto h : std::initializer_list<Mark>{{156, 111, 20, .58f, 0},
                                                      {122, 54, 11, .73f, 0},
                                                      {185, 66, 15, .67f, 0},
                                                      {102, 69, 5, .57f, 0},
                                                      {242, 90, 44, .46f, 0},
                                                      {257, 122, 12, .75f, 0},
                                                      {163, 86, 6, .77f, 0},
                                                      {-263, 190, 29, .70f, 0},
                                                      {-164, -58, 9, .86f, 0}}) {
                V p = unit(patch + (east * h.x + north * h.y) * (1.f / R));
                cat.list.push_back(make(p, h.r, h.f, ++key));
            }
        }
        if (young) {
            // Later, pale pinpricks across the flooded part of the gap.
            for (auto h : std::initializer_list<Mark>{{132, -52, 2.1f, .92f, .64f},
                                                      {-154, 15, 1.65f, .93f, .52f},
                                                      {-95, -16, 1.26f, .97f, .64f},
                                                      {81, -119, 2.48f, .98f, .69f},
                                                      {-29, 149, 1.38f, .93f, .39f}}) {
                V p = unit(patch + (east * h.x + north * h.y) * (1.f / R));
                cat.list.push_back(make(p, h.r, h.f, ++key, h.a));
            }
        }
        // Fresh shatter pits along the exposed northeast crest.
        Run fragment{U(0x6eb774ca + young)};
        for (int l = 0; l < (young ? 2200 : 31000); ++l) {
            V c = geo(32, 15), e = geo(122, 0), n = geo(32, 105);
            float dist = sqrtf(fragment.next()) * 1710.f, ang = fragment.next() * tau;
            if (fragment.next() < curve(970, 1710, dist))
                continue;
            V pos = unit(c + (e * cosf(ang) + n * sinf(ang)) * (dist / R));
            float r = 1.38f / sqrtf(1 - .989f * fragment.next());
            cat.list.push_back(make(pos, r, .17f + .73f * fragment.next(), fragment.key));
        }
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
