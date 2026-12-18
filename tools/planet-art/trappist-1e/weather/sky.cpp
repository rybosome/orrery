// The Breakwater. Spherical cloud fields, distance in km.
#include <cstdio>
#include <cmath>
#include <cstdlib>
#include <cstdint>
#include <vector>
#include <atomic>
#include <thread>
#include <algorithm>
#include <string>
#include <iostream>
#include <fstream>
using namespace std;
constexpr float PI = 3.14159265358979323846f, R = 5868.f, K = PI / 180.f, DEG = R * K;
enum Mode { Core, Plume, Street };
struct Way {
    float lon, lat, width, activity;
};
struct Band {
    Mode kind;
    int seed;
    vector<Way> knots;
};
#include "guides.hpp"
float sq(float x) { return x * x; }
float sat(float x) { return min(1.f, max(0.f, x)); }
float cubic(float x) { return x * x * (3 - 2 * x); }
float step(float l, float h, float x) { return cubic(sat((x - l) / (h - l))); }
float mix(float a, float b, float t) { return a + (b - a) * t; }
struct P {
    float x, y, z;
    P operator*(float t) const { return {x * t, y * t, z * t}; }
    P operator+(P t) const { return {x + t.x, y + t.y, z + t.z}; }
    P operator+(float t) const { return {x + t, y + t, z + t}; }
};
uint32_t hash32(uint32_t x) {
    x ^= x >> 16;
    x *= 0x7feb352d;
    x ^= x >> 15;
    x *= 0x846ca68b;
    x ^= x >> 16;
    return x;
}
constexpr uint32_t A = 0x19849131u, B = 0xad90777du, C = 0x9e3779b9u;
float rn(uint32_t i) { return (int32_t)hash32(i) * (1.f / 2147483648.f); }
float n3(P p) {
    int x = (int)floorf(p.x), y = (int)floorf(p.y), z = (int)floorf(p.z);
    float f = cubic(p.x - x), g = cubic(p.y - y), h = cubic(p.z - z);
    uint32_t i = A * x + B * y + C * z;
    auto plane = [&](uint32_t j) {
        return mix(mix(rn(j), rn(j + A), f), mix(rn(j + B), rn(j + B + A), f), g);
    };
    return mix(plane(i), plane(i + C), h);
}
float n2(float a, float b, uint32_t seed) {
    int x = (int)floorf(a), y = (int)floorf(b);
    uint32_t i = A * x + B * y + seed * C;
    float f = cubic(a - x);
    return mix(mix(rn(i), rn(i + A), f), mix(rn(i + B), rn(i + B + A), f), cubic(b - y));
}
float freq(P q, float km, int seed = 0) { return n3(q * (1.f / km) + float(seed * 17)); }
float warpy(float v, float b, float c, float d, float e) {
    return 105 * v + 55 * b + 26 * c + 12 * d + 5 * e;
}
// A jittered foam at each scale. Compute the union of dome profiles as an
// upper envelope. Unequal heights prevent a geometric paving pattern.
float caps(float x, float y, int seed) {
    int i = (int)floorf(x), j = (int)floorf(y);
    float m = -2;
    for (int a = i - 1; a <= i + 1; a++)
        for (int b = j - 1; b <= j + 1; b++) {
            uint32_t n = hash32(A * a + B * b + C * seed);
            float dx = x - a - .079f - (n & 255) * (.842f / 255),
                  dy = y - b - .079f - ((n >> 8) & 255) * (.842f / 255);
            float h = .2f + (n >> 24) * (.94f / 255);
            m = max(m, h - 1.62f * (dx * dx + dy * dy));
        }
    return sqrtf(max(0.f, m)) - .495f;
}

// Energy maxima within the plume field, centers of organized systems.
// East and north in body degrees, two horizontal scales in km, shear,
// fraction of vertical growth. A system is a cluster, not a single cloud.
struct Center {
    float lon, lat, r1, r2, slope, vigor;
};
const Center centers[] = {{-41.53, 17.06, 330, 210, -.52, .66}, {-38.70, 18.11, 281, 125, .42, .49},
                          {-34.01, 19.07, 381, 173, .32, .47},  {-27.3, 19.48, 444, 179, .58, .82},
                          {-22.65, 21.98, 488, 266, .14, 1.03}, {-17.81, 22.54, 388, 178, -.26, .94},
                          {-13.03, 21.66, 522, 255, -.36, 1.1}, {-8.75, 21.23, 598, 306, -.23, .90},
                          {-2.77, 20.1, 561, 296, -.52, 1.06},  {4, 18.74, 643, 294, -.35, .97},
                          {10.5, 15, 488, 220, -.32, 1.02},     {16.1, 15, 672, 229, .24, .84},
                          {-38.70, 8.88, 298, 151, .28, .52},   {-34, 10.8, 327, 175, .18, .76},
                          {-27.33, 12.01, 510, 218, .33, .90},  {-22.16, 12.56, 425, 218, .02, .94},
                          {-15.67, 13.36, 470, 186, -.2, .92},  {-9.13, 13.04, 633, 237, -.43, 1.06},
                          {-1.88, 12.77, 451, 226, .17, .83},   {-39.68, 1.44, 191, 148, .58, .68},
                          {-37.54, 1.98, 310, 196, .72, .97},   {-36.14, 3.89, 372, 200, .74, 1.10},
                          {-32.76, 6, 314, 225, -.38, 1.04},    {-29.04, 8.7, 328, 217, .41, 1.04},
                          {-26, 9.16, 302, 199, -.38, .79},     {-21.59, 8.05, 410, 264, -.1, 1.03},
                          {-16.2, 8.9, 480, 269, -.39, 1.1},    {-7.41, 9.07, 410, 189, .21, .94},
                          {-.32, 7.25, 509, 304, .11, .94},     {-36.90, -1.22, 250, 170, .4, .61},
                          {-33.23, 1.22, 316, 183, .78, .72},   {-30.55, 3.62, 306, 154, .73, .89},
                          {-28.30, 5.27, 323, 167, .27, .84},   {-24.07, 5.24, 365, 192, -.28, .85},
                          {-20.99, 2.67, 299, 171, .5, .85},    {-18.23, 4.28, 321, 153, .57, .94},
                          {-13.56, 5.31, 420, 250, .14, 1.1},   {-4.33, 4.81, 454, 308, -.31, .88},
                          {2.39, 3.22, 390, 284, -.27, .92},    {-31.82, -4.23, 296, 143, .7, .54},
                          {-28.25, -1.16, 424, 202, .96, .87},  {-25.43, 1.94, 389, 235, .73, .93},
                          {-21.83, .47, 334, 185, .08, .72},    {-16.64, 1.27, 353, 195, .62, .84},
                          {-10.76, 1.37, 414, 219, -.3, .94},   {-1.54, .92, 386, 198, -.27, .76},
                          {-28.8, -3.87, 280, 140, .62, .42},   {-24.22, -1.8, 301, 141, .78, .62},
                          {-21.1, -2.28, 302, 138, -.22, .61},  {-16.97, -3.82, 312, 212, -.52, .69},
                          {-9.62, -3.42, 481, 239, -.38, .74},  {-3.1, -5.50, 391, 170, -.42, .66},
                          {-56.59, -14.58, 141, 100, .73, .60}, {-55.16, -14.25, 131, 70, .77, .58},
                          {-53.66, -13.92, 145, 62, .20, .54},  {-36.87, -3.82, 155, 83, .89, .82},
                          {-35.67, -2.75, 176, 104, .97, 1.04}, {-35.13, -4.75, 118, 61, .89, .52},
                          {-35.23, -6.44, 90, 62, .56, .76},    {-36.45, -6.88, 112, 43, .57, .67},
                          {-49.58, -14.56, 76, 48, .58, .68},   {-11.41, 29.04, 423, 260, -.38, .40},
                          {-4.82, 26.96, 490, 175, -.52, .62},  {-1.26, 23.78, 417, 184, -.46, .62}};
float flow(int id, float d) { return rn(A * id + B * uint32_t(d)); }
float makeTower(float x, float y) {
    float a = 0;
    int id = 0;
    for (auto &j : centers) {
        id++;
        float u = (x - j.lon * DEG) / j.r1;
        if (fabsf(u) > 2.22f)
            continue;
        float v = (y - j.lat * DEG) / j.r2 - u * j.slope;
        if (fabsf(v) > 3.7f)
            continue;
        v += .32f * u * u;
        float m = 1.0f - .70f * u * u - .76f * v * v;
        // Overlapping cloudy fountains with progressively smaller companions.
        for (int k = 0; k < 8; k++) {
            int n = id * 31 + k;
            float du = u - .69f * flow(n, 1);
            float dv = v - .64f * flow(n, 2);
            float area = 2.2f + 1.01f * flow(n, 4);
            m = max(m, .81f + .39f * flow(n, 3) - area * (du * du + .74f * dv * dv));
        }
        float cap = step(-.57f, .41f, m) * sqrtf(max(.001f, m + .62f)) * .80f;
        a = max(a, cap * j.vigor);
    }
    return a;
}

struct Stream {
    Mode mode;
    float r, amp, dx, lat;
    int seed;
};
vector<Stream> column(float lon) {
    vector<Stream> c;
    for (auto &b : bands) {
        auto &pts = b.knots;
        if (lon <= pts.front().lon || lon >= pts.back().lon)
            continue;
        int i = 0;
        while (pts[i + 1].lon < lon)
            i++;
        Way p = pts[max(i - 1, 0)], a = pts[i], d = pts[i + 1], n = pts[min(i + 2, int(pts.size()) - 1)];
        float length = d.lon - a.lon, t = (lon - a.lon) / length;
        float u = (d.lat - p.lat) / (d.lon - p.lon), v = (n.lat - a.lat) / (n.lon - a.lon);
        float lat = mix(a.lat, d.lat, cubic(t)) + length * t * (1 - t) * (u * (1 - t) - v * t);
        float grad =
            ((d.lat - a.lat) * 6 * t * (1 - t) / length + u * (1 - 4 * t + 3 * t * t) + v * t * (3 * t - 2));
        c.push_back(
            {b.kind, mix(a.width, d.width, t), mix(a.activity, d.activity, cubic(t)), grad, lat, b.seed});
    }
    return c;
}
struct Fields {
    float tau, km, density;
};
struct Column {
    Fields low, high;
};
Column solve(P q, float lon, float lat, const vector<Stream> &flow) {
    // Fold shear into the radial frame. The large warped directions stay
    // continuous across the date line. Thin wisps use distances along a band.
    float v = freq(q, 638, 2), a = freq(q, 348, 8), s = freq(q, 1300, 9);
    P p = q + P{v, a, freq(q, 810, 19)} * 136;
    float b = freq(p, 270, 4), c = freq(p, 119, 5), d = freq(p, 64, 2), e = freq(p, 39, 9),
          f = freq(p, 17, 4);
    P w = p + P{b, c, freq(p, 195, 9)} * 53 + P{c, d, e} * 31;
    float bend = 105 * v + 54 * b + 35 * c + 15 * d + 7 * e + 3 * f;
    float mod = .65f + .32f * freq(w, 560) + .20f * freq(w, 241) + .11f * freq(w, 84) + .08f * f;
    float mass = 0, ice = 0, street = 0, thin = 0;
    // Non-axial thermal cells also extend beyond the convergence zone.
    float day = step(.12f, .83f, q.x / R);
    float conv =
        (.10f + .77f * step(.58f, .99f, q.x / R)) * (.7f + freq(w, 1153, 4) + .47f * freq(w, 628, 3));
    // Dry descending air on the far side with widely separated decks.
    float night = step(.18f, -.45f, q.x / R) * step(.06f, .72f, freq(w, 1287, 12) + .28f * c);
    float frost = step(.2f, .58f, freq(w, 811, 11) + .31f * freq(w, 301, 24) + .22f * d);
    float activity = step(-46, -22, lon) * step(73, 43, lon) * step(54, 30, abs(lat));
    mass = max(.0f, conv) * activity * .445f;
    float x = lon * DEG, y = lat * DEG;
    for (auto l : flow) {
        float rad = l.r, amp = l.amp;
        float t = (lat - l.lat) * DEG;
        if (abs(t) > 3.8f * rad + 330)
            continue;
        float warp = min(1.f, rad / 278);
        float dy = (t + bend * warp);
        uint32_t k = l.seed * 19 + 744;
        if (l.mode == Core) {
            float h = dy + rad * .41f * n2(x / 485, dy / 334, k);
            float span = rad * 1.46f;
            float gain = amp * (.97f + .28f * n2(x / 500, h / 431, k + 21));
            float out = gain * expf(-sq(h / span));
            float total = max(mass, out) + .15f * min(mass, out);
            mass = total;
        } else if (l.mode == Plume) {
            if (fabsf(dy) > 4.f * rad + 100)
                continue;
            // Nested transverse eddies shear a bundle of individual wisps.
            float u = x + .45f * bend;
            float g = warp + .14f;
            float h = dy +
                      g * (61.f * n2(u / 348, dy / 243, k) + 22.f * n2(u / 127, dy / 92, k + 8) + 13 * d) +
                      4 * e;
            float trail = n2(u / 124, h / 47, k + 91);
            float tuft = n2(u / 43, h / 21, k + 92);
            float whorl = n2(u / 19, h / 13, k + 96);
            float furl = n2((u + 6 * whorl) / 9, (h + 3 * whorl) / 4.5f, k + 101);
            h += 9 * trail + 4 * tuft + 2.3f * whorl + 1.03f * furl;
            float envelope = expf(-sq(h / (rad * 1.40f)));
            float width = rad * .45f + 24;
            float q0 = n2(u / 321, h / width, k + 13);
            float q1 = n2(u / 196, (h + 22 * q0) / (.54f * width), k + 17);
            float q2 = n2(u / 117, (h + 8 * q1 + 10 * q0) / (.249f * width), k + 70);
            float q3 = n2(u / 83, (h + 3 * q2 + 6 * q1) / (.122f * width), k + 3);
            float q4 = n2(u / 29, (h + 3 * q2 + 1.4f * q3) / 6.0f, k + 4);
            float slope = q0 * .36f + q1 * .26f + q2 * .21f + q3 * .19f + q4 * .14f + .068f * freq(w, 39, 2);
            slope +=
                .015f * freq(w, 12, 15) + .086f * n2(u / 30, (h + 1.53f * furl) / 3, k + 46) + .042f * furl;
            // Different directions and speed shear in the same wakes, fanning
            // into narrow side branches where tumbled humid air is being entrained.
            float h2 =
                dy +
                (.24f + g) * (72.f * n2(u / 394, dy / 271, k + 167) + 21.f * n2(u / 116, dy / 80, k + 127)) +
                2.5f * e;
            float h3 = .52f * dy + .48f * h2 + 14 * n2(u / 67, h2 / 52, k + 201);
            float tuft2 = 14 * n2(u / 88, h3 / 37, k + 112) + 6 * n2(u / 42, h3 / 21, k + 126);
            float tuft3 =
                4 * n2(u / 22, (h3 + tuft2) / 18, k + 166) + 1.7f * n2(u / 13, (h3 + tuft2) / 6, k + 148);
            float strand = h3 + tuft2 + tuft3;
            float feature = .43f * n2(u / 217, h2 / 62, k + 212) + .47f * n2(u / 120, strand / 27, k + 213) +
                            .37f * n2(u / 82, strand / 12, k + 215) + .24f * n2(u / 39, strand / 6, k + 221) +
                            .18f * n2(u / 17, strand / 3.5f, k + 227);
            float branch = sq(sat(.34f + feature)) * expf(-sq(h2 / (rad * 1.74f)));
            float gossamer = sat(.37f + slope);
            float cover =
                amp * (envelope * (.10f + 1.48f * gossamer * gossamer + .39f * gossamer) + .665f * branch);
            // Crossing jets under lighter shear. Explicit lane packets are restricted
            // to the western strait, a convergence of broad outflow and the cold wind.
            float gust = step(-55, -48, lon) * step(-31, -37, lon) * step(-17, -14, lat) * step(-1, -6, lat);
            if (gust > 0 && amp > 0 && (l.seed == 0 || l.seed == 4 || l.seed == 1)) {
                float streams = 0;
                for (uint32_t j = 0; j < 6; ++j) {
                    auto field = [&](float px, float py, int n) {
                        return n2(px, py, 1233 + j * 67 + n * 11 + k);
                    };
                    float center = 42.f * field(x / 441, dy / 368, 0) + 32.f * field(x / 202, dy / 318, 1) +
                                   9.f * field(x / 103, dy / 217, 2);
                    float a0 = dy + center + 17 * field(x / 253, dy / 117, 3);
                    float a1 = a0 + 12 * field(x / 103, a0 / 73, 4);
                    float a2 = a1 + 8 * field(x / 59, a1 / 43, 5) + 3 * field(x / 40, a1 / 30, 6);
                    float a3 = a2 + 2.1f * field(x / 21, a2 / 15, 7) + .97f * field(x / 12, a2 / 9, 8);
                    float shape = .46f * field(x / 244, a1 / 52, 9) + .44f * field(x / 144, a2 / 27, 10) +
                                  .34f * field(x / 96, a3 / 13, 11) + .29f * field(x / 53, a3 / 7, 12) +
                                  .22f * field(x / 37, a3 / 3.4f, 13) + .113f * field(x / 22, a3 / 1.7f, 14);
                    streams += sq(sat(.26f + shape)) * expf(-sq(a0 / (rad * .92f + .6f)));
                }
                float shear = expf(-sq(t / (rad * 1.47f)));
                float density = amp * (.58f * streams + .17f * shear) * (1.f + .22f * c + .28f * b);
                cover = mix(cover, density, gust * .94f);
            }
            ice += cover;
            thin += amp * envelope;
        } else {
            float h = dy + min(1.f, rad / 110) * (42 * n2(x / 328, dy / 190, k) + 19 * b + 12 * d + 5 * f);
            float large = n2(x / 418, h / 164, k + 1), medium = n2(x / 235, (h + 19 * large) / 57, k + 17);
            float rows = n2(x / 96, (h + 9 * medium + 5 * large) / 22, k + 11);
            float gain = amp * expf(-sq(h / (1.34f * rad)));
            street = max(street, gain * sat(.47f + .43f * large + .54f * medium + .33f * rows));
        }
    }
    // Floors preserved around western island snow. No hole for glint.
    float storm = mass * (.86f + .19f * mod);
    float core = 0, alt = 0, body = 0;
    if (mass > .00001f || (lon > -65 && lon < 35 && lat > -22 && lat < 43)) {
        float xx = x + 51 * v + 32 * b + 12 * c + 6 * d + 1.2f * e,
              yy = y + 39 * a - 35 * b + 11 * d + 5 * c + 1.5f * f;
        float u = xx + .51f * yy, v2 = yy - .73f * xx;
        float dome1 = caps(u / 531, v2 / 287, 371);
        float dome2 = caps(u / 167, v2 / 125, 291);
        float dome3 = caps(u / 83, v2 / 62, 212);
        float dome4 = caps(u / 43, v2 / 36, 8);
        float dome5 = caps(u / 17, v2 / 16, 6);
        float roll = dome2 * .180f + dome3 * .082f + dome4 * .030f + dome5 * .011f;
        float tower = makeTower(xx, yy);
        float grown = step(4, 22, lon) * step(84, 64, lon);
        float group = max(tower, step(.21f, 1.f, storm) * (.35f + grown * .5f + .55f * dome1));
        float compact = step(-42, -37, lon) * step(-28, -34, lon) * step(-10, -7, lat) * step(2, -3, lat);
        float cap = group + roll * (1.f + compact * .52f) + .062f * c + .033f * d + .016f * f;
        float puffs = max(.665f * storm, .739f * group) +
                      min(1.f, storm * 1.8f) * (.219f * cap + .143f * b + .073f * d);
        puffs += step(.05f, .54f, max(storm, group)) * .111f * (roll + d + .6f * e + .38f * f);
        core = step(.19f, 1.25f, puffs);
        alt = step(0, .54f, max(storm, group)) *
              clamp(.71f * storm + 4.47f * cap + .53f * core, -1.f, 6.85f) *
              (.20f + .80f * step(-52, -44, lon));
        body = sat(-.14f + .11f * core + .95f * sq(sq(cap)) + .13f * b + .044f * d);
    }
    float veil = 1.f - expf(-ice * .8f);
    float tau = 1 - (1 - core) * (1 - veil);
    float thick = mix(sat(.26f + .3f * veil + .36f * (ice - .68f * thin) + .07f * b), body, core);
    float z = 7.12f + .43f * s + .31f * v + .19f * b + .055f * d + .028f * f + alt;
    // Low clouds break into narrow rows that track the moving surface layer.
    float decks = .69f * night + .53f * day * step(-31, 26, lon) * step(148, 92, lon);
    float lower = street + (frost - .30f) * decks + .18f * decks + .48f * core;
    lower = max(.0f, lower);
    float cumulus = 0;
    if (lower > 0) {
        float tu = x + 13 * c + 6 * d + 4 * f, tv = y + 11 * b + 7 * d + 4 * e;
        float rolls = step(118, 91, abs(lon)) * step(70, 56, abs(lat)) *
                      (.70f * caps(tu / 34, tv / 31, 67) + .40f * caps(tu / 16, tv / 13, 21));
        float puffs = rolls * .57f + .26f * freq(q, 43, 23) + .18f * freq(q, 21, 8) + .22f * freq(q, 11, 11);
        float fuel = lower + min(1.f, 3.1f * lower) * puffs;
        cumulus = step(.672f, .966f, fuel);
    }
    // Over warm open water, condensation feeds a deeper and more
    // contiguous lower deck on the same updraft axes as the head.
    if (lon > -48 && lon < -34 && lat > -14 && lat < -7) {
        float coordinates = x + 5 * d + 2 * e;
        auto wake = [&](float lo, float la, float w, float h, float s) {
            float u = coordinates - lo * DEG, v = y - la * DEG - u * s + 2.2f * f + 4.2f * e;
            return expf(-sq(u / w) - sq(v / h));
        };
        float wet = .73f * wake(-42.39f, -10.72f, 61, 18, .22f) +
                    .71f * wake(-41.04f, -10.19f, 40, 22, .05f) +
                    .67f * wake(-40.55f, -10.36f, 24, 14, .13f) + .61f * wake(-43.99f, -11.42f, 32, 21, .35f);
        float spray = .40f * caps(x / 22, y / 18, 103) + .23f * freq(q, 39, 14) + .31f * freq(q, 15, 6) +
                      .21f * caps(x / 9, y / 8, 9) + .11f * freq(q, 6, 77);
        cumulus = max(cumulus, step(.54f, .92f, wet + spray * step(.03f, .29f, wet)));
    }
    float floor = step(.39f, 1.16f, storm) * sat(.72f + .19f * b + .11f * c + .07f * d + .08f * e);
    cumulus = max(floor, cumulus);
    float lz = 1.12f + .43f * b + .25f * e + .12f * f + 1.21f * cumulus + .82f * core;
    return {{cumulus, clamp(lz, .5f, 4.f), sat(.5f + .54f * cumulus + .11f * f)},
            {tau, clamp(z, 5.f, 15.f), thick}};
}
int main(int argc, char **argv) {
    if (argc != 4 && argc != 7) {
        cerr << "Use sky <dest> <width> <threads> [longitude latitude width_km]\n";
        return 1;
    }
    string out = argv[1];
    int W = stoi(argv[2]), H = W / 2, N = stoi(argv[3]);
    bool tile = argc == 7;
    float l = tile ? stof(argv[4]) * K : 0, p = tile ? stof(argv[5]) * K : 0,
          tileWidth = tile ? stof(argv[6]) : 0;
    if (tile)
        H = W;
    P forward = {cosf(l) * cosf(p), sinf(l) * cosf(p), sinf(p)};
    P east = {-sinf(l), cosf(l), 0}, north = {-sinf(p) * cosf(l), -sinf(p) * sinf(l), cosf(p)};
    vector<vector<Stream>> columns;
    for (int i = 0; i < W; i++)
        columns.emplace_back(column(((i + .5f) / W - .5f) * 360));
    vector<Column> field(W * H);
    vector<thread> pool;
    atomic<int> row(0);
    for (int n = 0; n < N; n++)
        pool.emplace_back([&]() {
            for (int j; (j = row++) < H;) {
                float lat = (.5f - (j + .5f) / H) * 180;
                float cl = cosf(lat * K), sl = sinf(lat * K);
                for (int i = 0; i < W; i++) {
                    float lon = ((i + .5f) / W - .5f) * 360;
                    P q = P{cosf(lon * K) * cl, sinf(lon * K) * cl, sl} * R;
                    if (tile) {
                        float u = ((i + .5f) / W - .5f) * tileWidth / R,
                              v = (.5f - (j + .5f) / H) * tileWidth / R;
                        q = (forward + east * u + north * v) * (R / sqrtf(1.f + u * u + v * v));
                        lat = asinf(q.z / R) / K;
                        lon = atan2f(q.y, q.x) / K;
                        field[j * W + i] = solve(q, lon, lat, column(lon));
                    } else
                        field[j * W + i] = solve(q, lon, lat, columns[i]);
                }
            }
        });
    for (auto &t : pool)
        t.join();
    ofstream ofs(out + "/fields.bin", ios::binary);
    ofs.write(reinterpret_cast<char *>(field.data()), field.size() * sizeof(Column));
    return ofs ? 0 : 1;
}
