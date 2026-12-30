// TRAPPIST-1 h. Body-space orogeny, excavation and mantling. Units km.
// No observer, light direction or source pixels needed here.
#include "impacts.hpp"
#include <atomic>
#include <thread>
#include <fstream>
#include <iostream>
#include <string>
#include <sstream>
using namespace impacts::detail;

struct Frame {
    V c, e, n;
    explicit Frame(V p) : c(p), e(unit(cross({0, 0, 1}, p))), n(cross(p, e)) {}
    V direction(float x, float y) const { return unit(c + (e * x + n * y) * (1 / R)); }
};
struct P {
    float x, y;
};
enum Event { Basin, Rim, Bite, Hollow, Rib, Frost };
struct Shape : Frame {
    Event event;
    float w, amp, reach;
    std::vector<P> points;
    Shape(V center, Event k, float width, float power, std::vector<V> &v)
        : Frame(center), event(k), w(width), amp(power), reach(0) {
        for (V p : v) {
            reach = std::max(reach, std::sqrt(len2(p - c)));
            points.push_back({dot(p, e) * R, dot(p, n) * R});
        }
        reach = sq(reach + (5 * w + 60) / R);
    }
    float distance(V p) const {
        float x = dot(p, e) * R, y = dot(p, n) * R;
        bool inside = false, closed = event != Rim && event != Rib;
        P a = closed ? points.back() : points.front();
        float m = 1.e10f;
        for (P b : points) {
            float dx = b.x - a.x, dy = b.y - a.y, u = x - a.x, v = y - a.y;
            if ((b.y > y) != (a.y > y) && u < dx * v / dy)
                inside = !inside;
            float t = sat((u * dx + v * dy) / (dx * dx + dy * dy + .0000001f));
            m = std::min(m, sq(u - t * dx) + sq(v - t * dy));
            a = b;
        }
        return std::sqrt(m) * (inside && closed ? -1 : 1);
    }
};
std::vector<Shape> forms;
void controls(const std::string &file) {
    std::ifstream in(file);
    std::string kind;
    float w, s;
    int n;
    while (in >> kind >> w >> s >> n) {
        V c{0, 0, 0};
        std::vector<V> pts;
        for (int i = 0; i < n; i++) {
            float lon, lat;
            in >> lon >> lat;
            V a = geo(lon, lat);
            pts.push_back(a);
            c = c + a;
        }
        if (kind == "crater") {
            recent.list.push_back(make(pts.front(), w, s, U(8881 + recent.list.size())));
        } else {
            auto k = kind == "basin"    ? Basin
                     : kind == "rim"    ? Rim
                     : kind == "bite"   ? Bite
                     : kind == "hollow" ? Hollow
                     : kind == "rib"    ? Rib
                                        : Frost;
            forms.emplace_back(unit(c), k, w, s, pts);
        }
    }
    if (forms.empty())
        throw std::runtime_error("No control file");
    distribution();
}
inline float noise(V p, float size, U seed) {
    p = p * (R / size);
    int x = int(std::floor(p.x)), y = int(std::floor(p.y)), z = int(std::floor(p.z));
    float a = smooth(p.x - x), b = smooth(p.y - y), c = smooth(p.z - z);
    const U A = 0x6c8e9cf5u, B = 0x9e3779b9u, C = 0x5f356495u;
    U k = seed + U(x) * A + U(y) * B + U(z) * C;
    auto l = [&](U i) { return mix(mix(rnd(i), rnd(i + A), a), mix(rnd(i + B), rnd(i + A + B), a), b); };
    return 2 * mix(l(k), l(k + C), c) - 1;
}
inline float hump(float x) { return sq(sat(1 - x * x)); }
struct Sample {
    float red, green, blue, h, rough, frost, wall, floor;
};
inline Sample evaluate(V p, bool site = true) {
    float broad = noise(p, 1140, 8934), mottle = noise(p, 455, 1894), hill = noise(p, 177, 176),
          lump = noise(p, 73, 3167), breaks = noise(p, 29, 5178), slip = noise(p, 13, 174),
          grit1 = noise(p, 5.7f, 964), fine = noise(p, 2.4f, 8734), micro = noise(p, 1.07f, 5618);
    float clast = .51f * hill + .31f * lump + .17f * breaks + .11f * slip + .085f * grit1;
    float strata = .63f * broad + .6f * mottle + .55f * clast;
    float fracture = breaks + .64f * slip + .38f * grit1 + .17f * fine;
    float surf = 0.25f * hill + .18f * lump + .087f * breaks + .054f * slip + .025f * grit1 + .01f * fine +
                 .004f * micro;
    float bench = 0, freshrock = 0, scar = 0, mantled = 0, old = 0, scarp = 0, rebound = 0, young = 0,
          east = 0, pit = 0, ledge = 0, sill = 0, cavity = 0, ice = 0;
    for (const auto &sh : forms) {
        if (len2(p - sh.c) > sh.reach && sh.event != Basin)
            continue;
        float d = sh.distance(p), w = sh.w, a = sh.amp;
        if (sh.event == Basin) {
            if (dot(p, sh.c) < .34f)
                continue;
            float spread = curve(1310.f, -140.f, d + 280 * strata + 130 * hill + 72 * breaks);
            mantled = std::max(mantled, spread * sh.amp);
        }
        if (d > w * 3.6f + 35)
            continue;
        if (sh.event == Basin) {
            d += 44 * hill + 25 * lump + 11 * breaks + 7 * slip;
            float f = curve(1.4f, -1.31f, d / w);
            old = std::max(old, f * a);
        } else if (sh.event == Rim) {
            float var = .22f * hill + .27f * lump + .34f * breaks + .22f * slip + .15f * grit1;
            float q = std::max(0.f, d / w + .27f * breaks + .18f * grit1);
            float block = sat(.7f + var * .92f);
            float ridge = hump(q / (1.63f + var * .42f)) * (.46f + .57f * block) +
                          .53f * hump((q - .22f * breaks - .16f * slip) / .84f) * block;
            float wear = .72f + .41f * clast + .36f * fracture;
            scarp = std::max(scarp, a * ridge * std::max(.1f, wear));
            scar = std::max(scar, a * hump(q / 1.31f) * sat(.78f + .27f * fracture + .3f * breaks));
            rebound = std::max(rebound, a * block * hump(q / 2.7f));
        } else if (sh.event == Bite) {
            d += 21 * lump + 18 * breaks + 7 * slip + 4 * grit1 + 2.6f * fine;
            float q = d / w;
            young = std::max(young, a * curve(.01f, -.54f, q));
            // Old basin cut: bright crushed highland crust exposed along the contact,
            // fresher and steeper than the distant side. Broken interior slump blocks.
            float cut = curve(.07f, .85f, old + .29f * breaks + .15f * slip);
            float damage = sat(.49f + .34f * hill + .34f * lump + .35f * fracture);
            float wall = hump((q + .144f) / (.76f + .24f * lump));
            bench = std::max(bench, a *
                                        (hump((q + .99f + slip * .1f + breaks * .19f) / .48f) +
                                         .7f * hump((q + 1.74f + breaks * .22f + lump * .34f) / .59f)) *
                                        (.35f + .65f * damage));
            freshrock = std::max(freshrock, a * (.21f + .97f * cut) * wall * (.68f + .52f * damage));
            float crags =
                hump(q / 1.08f) * (.57f + .28f * lump + .32f * fracture) + .28f * hump((q + .72f) / .24f);
            crags += hump((q + .25f + .19f * grit1) / .38f) * (.48f + .38f * breaks + .36f * grit1);
            east = std::max(east, a * (.75f + .51f * cut) * std::max(0.f, crags));
        } else if (sh.event == Hollow) {
            d += w * (.22f * breaks + .22f * slip + .15f * grit1 + .09f * fine + .051f * micro);
            float q = d / w;
            // The western bank is an older, partially buried shelf. Chipped upthrown
            // rock on the opposite edge survives as a narrow, younger scarp.
            float axial = R * dot(p, sh.e) - .98f * R * dot(p, sh.n);
            float fault = curve(-65.f, 55.f, axial);
            q *= .76f + .6f * fault;
            pit = std::max(pit, a * curve(.34f, -1.06f, q));
            ledge = std::max(
                ledge, a * (.1f + 1.08f * fault) *
                           (.98f * hump(q / .84f) + .24f * hump(q / 1.75f) + .14f * hump((q + .88f) / .22f)) *
                           (.88f + .16f * breaks + .24f * slip + .15f * grit1 + .075f * fine));
        } else if (sh.event == Rib) {
            sill = std::max(sill, a * hump(d / (w * 1.48f)) * (1 + .23f * slip + .24f * grit1 + .17f * fine));
        } else {
            float g = d + w * (.43f * grit1 + .24f * fine + .126f * micro + .105f * noise(p, .49f, 596));
            float bowl = curve(w * 1.45f, -w * .43f, g);
            cavity = std::max(cavity, a * bowl);
            ice = std::max(ice, a * curve(-.12f, -1.7f, g));
        }
    }
    auto buried = erased.query(p), fresh = recent.query(p);
    float mantle = sat(old * (1 - young)), rim = scarp * (1 - young);
    float mat = sat(.91f * old + .72f * young);
    float high = 1 - .85f * mat;
    float wear = std::max(.02f, 1 - .94f * old - .43f * young);
    float damage = sat(.82f + .57f * clast + .27f * strata);
    float h = .73f * strata + surf * 3.08f + buried.km * .82f * damage;
    h = mix(h, -1.35f + .2f * strata + .78f * surf + .144f * buried.km, old);
    h += 2.29f * rim + .46f * rebound + rim * (.43f * fracture + .29f * grit1) + rebound * (.52f * fracture);
    h = mix(h, -2.68f + .61f * strata + surf * 1.48f + .27f * buried.km, young);
    h += bench * (1.18f + .43f * breaks + .33f * grit1) + east * (2.48f + .43f * fracture + .18f * grit1);
    float ejecta = sat(mantled + .18f * surf);
    float shade = 89.f - 25.f * ejecta - 9 * curve(.18f, .43f, p.z) * ejecta - 10 * curve(.29f, .54f, p.z) +
                  17 * strata + 4.8f * fracture + 2.1f * grit1 + 2.4f * fine + 1.9f * micro;
    shade = mix(shade, 56 + 9.1f * strata + 2.4f * fracture + 2.2f * grit1 + fine, old);
    shade += high * damage * (buried.rim * 10 + buried.ejecta * 5 - buried.floor * 6) + 8 * rim +
             3 * rebound + 14 * scar * (1 - young);
    shade = mix(shade, 74 + 12 * strata + 4.8f * fracture + 3.1f * grit1 + 1.6f * fine, young) + 5 * east +
            5 * east * fracture + 29 * freshrock + 8 * bench;
    float q = 1 - .9f * pit;
    h += fresh.km * .84f * q;
    shade += q * (20 * fresh.rim + 7 * fresh.ejecta - 12 * fresh.floor + 3 * fresh.uplift);
    if (pit + ledge + sill + cavity > 0) {
        h = mix(h, -3.33f + .086f * fracture + .04f * grit1 + .016f * fine + .009f * micro, pit);
        h += ledge * 2.25f + sill * 1.67f - cavity * 3.65f;
        shade += sq(ledge) * 41 + ledge * 14 + sill * 10;
        shade = mix(shade, 38 + 4 * fracture + 2 * grit1 + 3 * fine + 2 * micro, .86f * pit);
        float rubble = noise(p, .42f, 4313);
        float sand = noise(p, .23f, 1212);
        h += (.048f * grit1 + .034f * fine + .017f * micro + .012f * rubble + .006f * sand) *
             (.86f * pit + ledge + sill) * (1 - .68f * ice);
        shade += (3 * rubble + 2 * sand) * sat(pit + ledge);
        ice *= curve(.38f, .95f, pit) * curve(.56f, .14f, sill) *
               curve(-.88f, -.17f, grit1 + .5f * fine + .39f * micro + .31f * rubble + .21f * sand);
    }
    // Decide the occurrence of exposed deposits only from the STATIC relief.
    // Albedo never receives the result of a dynamic lighting computation.
    if (site && ice > .001f) {
        V e = unit(cross({0, 0, 1}, p));
        float horizon = -1;
        for (float run :
             {3.f, 5.f, 7.f, 9.f, 12.f, 15.f, 18.f, 21.f, 25.f, 29.f, 33.f, 38.f, 44.f, 51.f, 61.f}) {
            float z = evaluate(unit(p + e * (run / R)), false).h * .001f;
            horizon = std::max(horizon, (z - h) / run - .5f * run / R);
        }
        float req = p.z > .08f ? .222f : .157f;
        ice *= curve(req, req + .022f, horizon);
    }
    float t = sat(.49f + .48f * strata + .3f * clast);
    float ore = 187 + 24 * grit1 + 18 * fine + 18 * micro;
    float red = mix(shade + 3, ore * .934f, ice);
    float green = mix(shade - 2 - t * 1.5f, ore * .965f, ice);
    float blue = mix(shade - 4 - t * 3.8f, ore * 1.026f, ice);
    float rough = sat(.846f + .042f * clast + .032f * breaks - .12f * ice + .011f * mat -
                      .048f * sat(ledge + east + rim));
    // Isostatic rebound limits the deepest interiors.
    if (h < -5.0f)
        h = -5.f + 2.8f * std::tanh((h + 5.f) / 2.8f);
    if (h > 5.0f)
        h = 5.f + 2.8f * std::tanh((h - 5.f) / 2.8f);
    return {red, green, blue, 1000 * h, rough, ice, sat(rim + east + ledge), mantle};
}
int main(int argc, char **argv) {
    if (argc != 10)
        return 2;
    controls(argv[1]);
    std::ofstream out(argv[2], std::ios::binary);
    int w = std::stoi(argv[3]), threads = std::stoi(argv[4]), ss = std::stoi(argv[8]);
    double span = std::stod(argv[7]);
    int h = span ? w : w / 2;
    Frame f(geo(std::stof(argv[5]), std::stof(argv[6])));
    if (std::string(argv[9]) == "check") {
        for (int j = 0; j <= 2048; j++) {
            double a = (j / 2048. - .5) * M_PI;
            for (double b : {-M_PI, M_PI}) {
                V p{float(cos(a) * cos(b)), float(cos(a) * sin(b)), float(sin(a))};
                Sample s = evaluate(p);
                out.write((char *)&s, sizeof(s));
            }
            for (auto sign : {1, -1})
                for (double b : {a, 3 * a}) {
                    V p{float(cos(M_PI / 2) * cos(b)), float(cos(M_PI / 2) * sin(b)), float(sign)};
                    Sample s = evaluate(p);
                    out.write((char *)&s, sizeof(s));
                }
        }
        return !out;
    }
    // Bounded chunks. Writes stay in north-to-south row order independent of scheduling.
    std::vector<Sample> band(128 * w);
    float dx[4] = {-.375f, .125f, .375f, -.125f}, dy[4] = {-.125f, -.375f, .125f, .375f};
    for (int y0 = 0; y0 < h; y0 += 128) {
        std::atomic<int> next(y0);
        int end = std::min(h, y0 + 128);
        auto job = [&]() {
            for (int y = next++; y < end; y = next++) {
                for (int x = 0; x < w; x++) {
                    Sample total{};
                    for (int k = 0; k < ss; k++) {
                        double u = (x + .5 + (ss > 1 ? dx[k] : 0)) / w - .5,
                               v = .5 - (y + .5 + (ss > 1 ? dy[k] : 0)) / h;
                        V p;
                        if (span)
                            p = f.direction(u * span, v * span);
                        else
                            p = {float(cos(v * M_PI) * cos(u * 2 * M_PI)),
                                 float(cos(v * M_PI) * sin(u * 2 * M_PI)), float(sin(v * M_PI))};
                        Sample s = evaluate(p);
                        total.red += s.red;
                        total.green += s.green;
                        total.blue += s.blue;
                        total.h += s.h;
                        total.rough += s.rough;
                        total.frost += s.frost;
                        total.wall += s.wall;
                        total.floor += s.floor;
                    }
                    float t = 1.f / ss;
                    band[(y - y0) * w + x] = {total.red * t,  total.green * t, total.blue * t,
                                              total.h * t,    total.rough * t, total.frost * t,
                                              total.wall * t, total.floor * t};
                }
            }
        };
        std::vector<std::thread> pool;
        for (int i = 0; i < threads; i++)
            pool.emplace_back(job);
        for (auto &t : pool)
            t.join();
        out.write((char *)band.data(), (end - y0) * w * sizeof(Sample));
    }
    return !out;
}
