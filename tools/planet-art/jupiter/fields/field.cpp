// June 2019 Jupiter cloud fields. Coordinates in east, north planetographic
// degrees. Intrinsic color and optical proxies only. No sun or view inputs.
#include <algorithm>
#include <array>
#include <atomic>
#include <cmath>
#include <cstdint>
#include <fstream>
#include <iostream>
#include <thread>
#include <vector>

using std::vector;
using u32 = uint32_t;
struct P {
    float x, y;
    P operator+(P b) const { return {x + b.x, y + b.y}; }
    P operator-(P b) const { return {x - b.x, y - b.y}; }
    P operator*(float k) const { return {x * k, y * k}; }
    float dot(P v) const { return x * v.x + y * v.y; }
    float sq() const { return x * x + y * y; }
    P perp() const { return {-y, x}; }
    P rot(P cs) const { return {x * cs.x - y * cs.y, x * cs.y + y * cs.x}; }
    P rot(float angle) const { return rot({cosf(angle), sinf(angle)}); }
    P normalized() const { return *this * (1 / sqrtf(.000001f + sq())); }
    P doubled() const { return P{x * x - y * y, 2 * x * y} * (1 / (.0001f + sq())); }
};
constexpr float rad = .017453292519943295;
inline float sat(float v) { return std::min(1.f, std::max(0.f, v)); }
inline float ease(float t) { return t * t * (3 - 2 * t); }
inline float ramp(float a, float b, float x) { return ease(sat((x - a) / (b - a))); }
inline float mix(float a, float b, float t) { return a + (b - a) * t; }
inline P mix(P a, P b, float t) { return a + (b - a) * t; }
inline float gap(float v) { return v > 180 ? v - 360 : (v < -180 ? v + 360 : v); }
inline float bell(float x) { return 1 - ramp(.03f, 1, x * x); }
inline float sq(float x) { return x * x; }
using Field = std::array<float, 10>;
using Pixel = std::array<float, 6>;
using Grid = vector<Field>;
Grid base(3600 * 1800);
vector<float> filaments(3840 * 1920);
float accent(P p) {
    if (p.x < 41 || p.x > 87 || p.y > -7 || p.y < -29)
        return 0;
    float x = (p.x - 40) * 80 - .5f, y = (-6 - p.y) * 80 - .5f;
    int i = int(x), j = int(y);
    const float *d = filaments.data() + 3840 * j + i;
    return mix(mix(d[0], d[1], x - i), mix(d[3840], d[3841], x - i), y - j);
}

struct Jet {
    float y, w, e, s;
};
struct Segment {
    P a, b;
    float w, e, s;
};
struct Vortex {
    P center, radii;
    float torque, tilt, energy, collar;
    P cs;
};
vector<Jet> jets;
vector<Segment> lines;
vector<Vortex> cells[3];
u32 seed;
float gdetail, gweather, gpolar, gconv, capLow, capHigh, gspin, gentrain, gplumes;
int quadrature;
bool controls(std::istream &f) {
    f >> seed >> gdetail >> gweather >> gpolar >> gconv >> capLow >> capHigh >> gspin >> gentrain >>
        gplumes >> quadrature;
    int n = 0;
    f >> n;
    jets.resize(n);
    for (auto &j : jets)
        f >> j.y >> j.w >> j.e >> j.s;
    f >> n;
    lines.resize(n);
    for (auto &v : lines)
        f >> v.a.x >> v.a.y >> v.b.x >> v.b.y >> v.w >> v.e >> v.s;
    for (auto &set : cells) {
        f >> n;
        set.resize(n);
        for (auto &v : set) {
            f >> v.center.x >> v.center.y >> v.radii.x >> v.radii.y >> v.torque >> v.tilt >> v.energy >>
                v.collar;
            v.cs = {cosf(v.tilt * rad), sinf(v.tilt * rad)};
            v.center.x = gap(v.center.x);
        }
    }
    return !f.fail();
}

// Cubic source reconstruction with wrap across the OPAL mosaic seam.
inline std::array<float, 4> weights(float t) {
    float y = t * t, z = t * y;
    return {y - .5f * (t + z), 1 - 2.5f * y + 1.5f * z, .5f * t + 2 * y - 1.5f * z, .5f * (z - y)};
}
Field sample(P p) {
    float x = 10 * p.x - .5f, y = 899.5f - 10 * p.y;
    int i = int(floorf(x)), j = int(floorf(y));
    auto a = weights(x - i), b = weights(y - j);
    i += 3600;
    Field out{};
    for (int row = 0; row < 4; row++) {
        int start = 3600 * std::clamp(j + row - 1, 0, 1799);
        auto &r0 = base[start + (i - 1) % 3600], &r1 = base[start + i % 3600],
             &r2 = base[start + (i + 1) % 3600], &r3 = base[start + (i + 2) % 3600];
        for (int k = 0; k < 10; k++)
            out[k] += b[row] * (a[0] * r0[k] + a[1] * r1[k] + a[2] * r2[k] + a[3] * r3[k]);
    }
    return out;
}

// Passive dye carriers, periodic only in longitude and sampled in degrees.
// Two independent channels per knot. All detail levels share these coordinates.
inline P knot(int x, int y, u32 z) {
    u32 k = (u32(x) * 1597334677u) ^ (u32(y) * 3812015801u) ^ z;
    k = (k ^ (k >> 16)) * 0x7feb352du;
    k = (k ^ (k >> 15)) * 0x846ca68bu;
    k ^= k >> 16;
    return {float(int(k & 65535u) - 32768) / 32768, float(int(k >> 16) - 32768) / 32768};
}
template <int G> inline P ink(P p, u32 z) {
    float x = p.x * (G / 360.f), y = p.y * (G / 360.f);
    int i = int(floorf(x)), j = int(floorf(y));
    float s = ease(x - i), t = ease(y - j);
    i = i < 0 ? i + G : i;
    int k = i + 1 == G ? 0 : i + 1;
    z = seed + z * 3279962631u;
    return mix(mix(knot(i, j, z), knot(k, j, z), s), mix(knot(i, j + 1, z), knot(k, j + 1, z), s), t);
}
template <int G> inline P readAlong(P p, P side, u32 z) {
    // A short integration over the local streamline. Six intervals support
    // one narrow coherent streamer without imposing a repeated wave train.
    P d = side * (.62f * 360.f / G);
    return ink<G>(p, z) * .24f + (ink<G>(p - d, z) + ink<G>(p + d, z)) * .19f +
           (ink<G>(p - d * 2, z) + ink<G>(p + d * 2, z)) * .13f +
           (ink<G>(p - d * 3, z) + ink<G>(p + d * 3, z)) * .06f;
}

#include "circulation.hpp"

// Differential rotation on a sparse hierarchy of small, overlapping cells.
// Compose the maps in scale order. Each local rotation advects a cloud
// without dilating its area. Randomized support and rotation avoid replicas.
template <int G> P stir(P p, u32 tag, float energy) {
    constexpr float width = 360.f / G;
    P f = p * (1 / width);
    int x = int(floorf(f.x)), y = int(floorf(f.y));
    P result = f - P{float(x), float(y)};
    P start = result;
    for (int mon = -1; mon <= 1; mon++)
        for (int k = -1; k <= 1; k++) {
            int i = x + k, j = y + mon;
            i = i < 0 ? G + i : i >= G ? i - G : i;
            P jitter = knot(i, j, tag * 349376221u + seed);
            P center = {.50f + k + jitter.x * .36f, .50f + mon + jitter.y * .36f};
            P d = start - center;
            if (d.sq() > .86f)
                continue;
            P phase = knot(i, j, tag * 233832107u + seed);
            float m = phase.x * (.72f + .23f * jitter.y);
            float decay = .61f + .25f * phase.y;
            float z = 1 - sat(d.sq() / (decay * decay));
            float theta = energy * m * (z * z) * (2.2f + 2.7f * z);
            if (theta != 0.f)
                result = result + (d.rot(theta) - d);
        }
    return p + (result - start) * width;
}
// Smooth shoulder preserves most of the data range and prevents hard clips
// in the most vigorous inferred convective plumes.
float bound(float v, float hi, float margin) {
    if (v < margin)
        return margin * expf((v - margin) / margin);
    if (v > hi - margin)
        return hi - margin * expf((hi - margin - v) / margin);
    return v;
}
struct Weather {
    float pigment, thick, uplift;
    P pull;
};
Weather weather(P raw, Field m, float pixel, int kind) {
    bool polar = kind != 0;
    u32 h = kind * 1000;
    P large = ink<119>(raw, h + 13);
    P wind = ink<274>(raw + large * .59f, h + 17);
    P small = ink<762>(raw + wind * .24f, h + 19);
    float jet = 0, swirl = 0, stream = 0, collar = 0, cap = 0;
    P axis = {m[6] * 1.8f, m[7] * 1.8f};
    if (!polar) {
        // Jet positions are broad influence envelopes. The stretched folds
        // live on the observed brightness and spectral boundaries.
        float cross = raw.y + .64f * large.y + .19f * wind.y;
        float deflect = 1 - bell((raw.x - 72) / 15) * bell((raw.y + 21) / 11);
        for (auto &j : jets) {
            float w = bell((cross - j.y) / j.w) * deflect;
            jet += w * j.e;
            axis.x += w * j.s;
        }
        if (raw.x > 25 && raw.x < 95 && raw.y < -6 && raw.y > -33) {
            P sum{};
            float strength = 0;
            for (auto &l : lines) {
                P u = l.b - l.a, d = raw + wind * .12f - l.a;
                if (fabsf(d.x) > 7 || fabsf(d.y) > 7)
                    continue;
                float t = sat(d.dot(u) / u.sq());
                float fall = 1 - ramp(.01f, l.w * l.w, (d - u * t).sq());
                sum = sum + u.doubled() * (fall * l.s);
                strength += fall;
                stream = std::max(stream, fall * l.e);
            }
            axis = axis + sum * (1.45f / std::max(1.f, strength));
        }
    } else {
        float radius = sqrtf(raw.sq());
        axis = raw.perp().doubled() * (.27f * ramp(5, 18, radius));
        cap = 1 - ramp(4, 13, radius);
    }
    // Backtrace a passive tracer through the principal circulation cells.
    // Cell scale varies from the Red Spot to its narrow downstream knots.
    P skein = ink<1432>(raw + small * .069f, h + 59);
    P ripple = ink<3111>(raw + skein * .041f, h + 61);
    float mixPower = sat(.42f + .31f * large.x + .23f * wind.y + .29f * m[8] + .27f * stream);
    // Keep the Spot's long, uninterrupted leading edge and the quiet
    // interior of the southern bright zone. Most breakdown belongs in the
    // counterflow and the series of smaller cells west of the shoulder.
    float atSpot =
        polar ? 0.f
              : 1 - ramp(.92f, 1.69f, sqrtf(sq((raw.x - 73.21f) / 8.05f) + sq((raw.y + 22.45f) / 5.82f)));
    float atHook = polar ? 0.f : bell((raw.x - 52.f) / 14.5f) * bell((raw.y + 16.4f) / 4.6f);
    float pressure = gspin * (.14f + mixPower * .65f) * (1 - .64f * atSpot) * (1 - .29f * atHook);
    P packet = raw;
    if (pixel < .01f)
        packet = stir<12757>(packet, h + 167, pressure * .71f);
    if (pixel < .02f)
        packet = stir<5281>(packet, h + 162, pressure * .81f);
    packet = stir<2243>(packet, h + 160, pressure);
    packet = stir<919>(packet, h + 165, pressure);
    packet = stir<337>(packet, h + 163, pressure * .85f);
    packet = stir<142>(packet, h + 169, pressure * .46f);
    P turn = packet - raw;
    P q = packet + large * .28f + wind * .086f;
    for (auto &v : cells[kind]) {
        P delta = raw - v.center;
        if (fabsf(delta.y) > 2.f * (v.radii.x + v.radii.y))
            continue;
        if (!polar)
            delta.x = gap(delta.x);
        if (fabsf(delta.x) > 2.f * (v.radii.x + v.radii.y))
            continue;
        P offset =
            wind * (.076f * std::min(1.7f, v.radii.x)) + small * .047f + skein * .027f + ripple * .011f;
        offset = offset + turn * (.76f * std::min(v.radii.x, 1.f));
        P local = (delta + offset).rot({v.cs.x, -v.cs.y});
        P u = {local.x / v.radii.x, local.y / v.radii.y};
        float rr = u.sq();
        if (rr >= 3.24f)
            continue;
        float r = sqrtf(rr), edge = 1 - ramp(1.12f, 1.8f, r);
        float radius = bell((r - .91f) / .64f) * edge;
        float a = v.torque * (1 - .41f * ramp(0, 1.2f, r)) * (1 - ramp(.46f, 1.69f, r));
        if (polar)
            a *= .86f + .29f * large.x + .23f * wind.y;
        P u2 = u.rot(a) - u;
        q = q + P{u2.x * v.radii.x, u2.y * v.radii.y}.rot(v.cs);
        P tangent = P{-u.y * v.radii.x, u.x * v.radii.y}.rot(v.cs);
        axis = axis + tangent.doubled() * (edge * ramp(.04f, .47f, r) * (.67f + radius * .65f));
        swirl = std::max(swirl, edge * v.energy);
        float outer = bell((r - .98f) / .2f), inner = bell((r - .73f) / .23f);
        collar += v.collar * (outer - inner * .72f) * (1 + .7f * wind.x);
    }
    // Large filaments depend on shear and contrast, suppressed inside the
    // quiet white zones. Finer details taper with the sampling footprint.
    float energy = sat(jet + .84f * m[8] + .69f * stream + swirl);
    float coherent = sat(sqrtf(axis.sq()) * 1.35f);
    P direction = P{1, 0}.rot(.5f * atan2f(axis.y, axis.x) + wind.x * .36f + small.y * .22f);
    direction = direction * (.85f * coherent);
    float ruptures = sat(.38f + wind.x * .38f + large.y * .41f + .3f * swirl);
    P broad = ink<304>(q, h + 26);
    // Fraying depends on the available room across the jet. Carriers with
    // different lifetimes arrive at a different angle to the same front.
    P secondary = mix(packet, q, .29f) + wind * .25f + small * .068f;
    P shelter = ink<503>(secondary, h + 133);
    secondary = secondary + shelter * .32f + skein * .041f + ripple * .028f;
    P tangle = ink<1127>(secondary, h + 138);
    P threads = ink<2477>(secondary + tangle * .103f, h + 143);
    float lace = ink<4319>(secondary + tangle * .097f + threads * .049f, h + 144).x;
    q = q + broad * (.14f + .11f * ruptures) + small * .083f + skein * .035f + ripple * .021f;
    P middle = readAlong<707>(q, direction, h + 53);
    q = q + middle * .08f + ink<1500>(q, h + 38) * (.029f + .033f * ruptures);
    P fine = readAlong<1604>(q, direction, h + 69);
    q = q + fine * .04f + ink<2971>(q, h + 45) * .025f;
    P strand = readAlong<3279>(q, direction, h + 83);
    P sum = middle * .74f + fine * .63f + strand * (.44f * (1 - ramp(.036f, .09f, pixel)));
    if (pixel < .055f) {
        q = q + strand * .016f + ink<5851>(q, h + 68) * .011f;
        P a = readAlong<6391>(q, direction, h + 95);
        sum = sum + a * (.31f * (1 - ramp(.018f, .055f, pixel)));
        if (pixel < .028f) {
            q = q + a * .009f + ink<12781>(q, h + 71) * .005f;
            P b = readAlong<13153>(q, direction, h + 127);
            sum = sum + b * (.22f * (1 - ramp(.009f, .028f, pixel)));
            if (pixel < .013f) {
                q = q + b * .004f + ink<26551>(q, h + 87) * .0024f;
                P c = readAlong<26437>(q, direction, h + 112);
                sum = sum + c * (.15f * (1 - ramp(.005f, .013f, pixel)));
                if (pixel < .006f) {
                    q = q + c * .0022f;
                    sum = sum + readAlong<49157>(q, direction, h + 121) * .11f;
                }
            }
        }
    }
    // Narrow bright tufts emerge where folds collide. The surrounding dye
    // and its dim return retain the observed local color.
    // Small roiling patches and their frayed boundaries survive differential
    // rotation. Keep a second, higher population close to the local wind.
    P curl = wind * .17f + small * .132f + skein * .047f + ripple * .027f + turn * .89f;
    P buds = ink<918>(raw + curl, h + 146);
    P rip = ink<2330>(raw + curl + buds * .081f, h + 151);
    P fray = ink<4018>(raw + curl + buds * .093f + rip * .049f, h + 153);
    float lift = buds.y * .66f + rip.y * .57f + fray.y * .42f + sum.y;
    float burst = ramp(.18f, .85f, ruptures + .19f * small.x + .32f * shelter.x);
    float tuft = burst * (ramp(-.04f, .66f, lift) - .29f) * gplumes;
    float islands = ramp(-.17f, .23f, tangle.y + .41f * threads.y + .23f * lace) - .49f;
    float debris = .34f * tangle.x + .29f * threads.x + .51f * islands + .16f * lace;
    float tone = (.84f + .38f * atSpot) * sum.x + .69f * tuft + .17f * sum.y +
                 (.39f + .45f * mixPower + .15f * atHook) * (1 - .37f * atSpot) * debris;
    float upl = sat(.5f + .8f * sum.y + .32f * tuft);
    float quiet = m[9] * ramp(.66f, .96f, m[1]);
    float strength = (.037f + .104f * energy) * (.84f + .29f * ruptures) * (1 - .65f * quiet);
    float pigment = (tone + .14f * broad.x + .24f * collar) * strength * gweather * (1 - .54f * atSpot);
    if (!polar) {
        P displacement = turn * .37f + wind * .127f + small * .069f + skein * .041f + ripple * .012f;
        P tip = raw + displacement + threads * .026f;
        float amount = accent(tip) * (1.f + .32f * atSpot + .4f * atHook);
        pigment += amount * (.81f + .53f * sum.y + .52f * shelter.x + .29f * lace);
        tuft += amount * 2.1f;
    }
    if (polar) {
        float broadScale = ink<121>(raw + large * .66f + wind * .52f, h + 22).x;
        float diffuse = .42f * large.y + .46f * broadScale + .58f * broad.x + tone;
        pigment = gpolar * (.081f + .038f * cap + .035f * swirl) * (diffuse + .23f * collar);
        strength = .069f;
    }
    P pull = turn * .38f + shelter * .081f + tangle * .044f + threads * .021f + fine * .061f + strand * .024f;
    P normal = direction.perp();
    pull = pull - normal * (.64f * normal.dot(pull));
    pull = pull * ((.32f + .72f * energy) * gentrain * (1 - .47f * atSpot));
    return {pigment, (.61f * sum.y + .52f * tuft + .3f * middle.x + .29f * islands) * strength * gconv,
            (upl - .5f) * strength * 1.45f * gconv, pull};
}

Pixel evaluate(P p, float s) {
    Field a = sample(p);
    float blend = ramp(capLow, capHigh, fabsf(p.y));
    Weather w{};
    if (blend < 1)
        w = weather(p, a, s, 0);
    if (blend > 0) {
        float ang = p.x * rad;
        P polar = P{cosf(ang), sinf(ang)} * (90 - fabsf(p.y));
        Weather b = weather(polar, a, s, p.y > 0 ? 1 : 2);
        w = {mix(w.pigment, b.pigment, blend), mix(w.thick, b.thick, blend), mix(w.uplift, b.uplift, blend),
             w.pull * (1 - blend)};
    }
    if (blend < 1)
        a = sample(p + w.pull);
    P tracerValue = tracer::lookup(p);
    float delta = w.pigment;
    float swirl = .19f * tanhf(tracerValue.x / .19f), plume = tracerValue.y;
    if (swirl < 0)
        swirl *= 1 - .56f * (1 - ramp(.29f, .61f, a[1])) * (1 - ramp(61, 65, p.x));
    float chroma = ramp(.28f, .52f, a[0] - a[2]);
    float tint = 1 - .68f * chroma;
    return {bound(a[0] + delta * (1 - .22f * chroma) + swirl + .25f * plume, 1.2f, .035f),
            bound(a[1] + delta * mix(.53f, 1, 1 - chroma) + swirl * (1 - .35f * chroma) + .52f * plume, 1.2f,
                  .035f),
            bound(a[2] + delta * tint + swirl * (1 - .67f * chroma) + .59f * plume, 1.2f, .035f),
            bound(a[3] + w.thick + .46f * delta + .66f * plume, 1, .047f),
            bound(a[4] + .22f * w.thick + .09f * plume, 1, .047f),
            bound(a[5] + w.uplift + 1.26f * delta + .74f * plume + .54f * swirl, 1, .079f)};
}

int main(int n, char **args) {
    if (n == 5) {
        std::ifstream f(args[2]);
        if (!controls(f))
            return 3;
        tracer::read(f);
        return tracer::build(args[3], atoi(args[4]));
    }
    if (n != 12)
        return 2;
    std::ifstream obs(args[1], std::ios::binary), parameters(args[2]);
    std::ofstream dst(args[3], std::ios::binary);
    if (!obs.read(reinterpret_cast<char *>(base.data()), base.size() * sizeof(Field)) ||
        !controls(parameters))
        return 3;
    tracer::read(parameters);
    if (!tracer::load(args[11]))
        return 5;
    std::ifstream dye(args[10], std::ios::binary);
    if (!dye.read(reinterpret_cast<char *>(filaments.data()), filaments.size() * sizeof(float)))
        return 4;
    int width = atoi(args[4]), height = atoi(args[5]), workers = atoi(args[9]);
    double west = atof(args[6]), north = atof(args[7]), step = atof(args[8]) / width;
    vector<Pixel> plate(width * height);
    std::atomic<int> next{0};
    auto part = [&] {
        for (int y; (y = next.fetch_add(1)) < height;) {
            for (int x = 0; x < width; x++) {
                P p = {float(west + step * (x + .5)), float(north - step * (y + .5))};
                if (quadrature == 1)
                    plate[y * width + x] = evaluate(p, float(step));
                else {
                    Pixel sum{};
                    for (int j = 0; j < quadrature; j++)
                        for (int i = 0; i < quadrature; i++) {
                            P z = {(i + .5f) / quadrature - .5f, (j + .5f) / quadrature - .5f};
                            auto t = evaluate(p + z * float(step), float(step));
                            for (int c = 0; c < 6; c++)
                                sum[c] += t[c];
                        }
                    for (int c = 0; c < 6; c++)
                        plate[y * width + x][c] = sum[c] / (quadrature * quadrature);
                }
            }
        }
    };
    vector<std::thread> threads;
    for (int i = 0; i < workers; i++)
        threads.emplace_back(part);
    for (auto &th : threads)
        th.join();
    dst.write(reinterpret_cast<char *>(plate.data()), plate.size() * sizeof(Pixel));
    return !dst.good();
}
