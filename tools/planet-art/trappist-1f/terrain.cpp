// The Offset. Continuous surface evaluator, all distances in km except elevation (m).
#include <algorithm>
#include <atomic>
#include <array>
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <fstream>
#include <iostream>
#include <string>
#include <thread>
#include <vector>
using namespace std;
constexpr double rad = M_PI / 180, R = 6664;
inline double sq(double x) { return x * x; }
inline double sat(double x) { return clamp(x, 0., 1.); }
inline double smooth(double x) {
    x = sat(x);
    return x * x * (3 - 2 * x);
}
inline double s(double a, double b, double x) { return smooth((x - a) / (b - a)); }
inline double mix(double a, double b, double x) { return a + (b - a) * x; }
inline double tent(double x) { return max(0., 1. - abs(x)); }
struct V {
    double x, y, z;
    V operator+(V b) const { return {x + b.x, y + b.y, z + b.z}; }
    V operator-(V b) const { return {x - b.x, y - b.y, z - b.z}; }
    V operator*(double a) const { return {x * a, y * a, z * a}; }
    double dot(V b) const { return x * b.x + y * b.y + z * b.z; }
    V cross(V b) const { return {y * b.z - z * b.y, z * b.x - x * b.z, x * b.y - y * b.x}; }
    double len() const { return sqrt(dot(*this)); }
    V unit() const { return *this * (1. / len()); }
};
V mix(V a, V b, double t) { return a + (b - a) * t; }
V xyz(double lon, double lat) {
    double c = cos(lat * rad);
    return {c * cos(lon * rad), c * sin(lon * rad), sin(lat * rad)};
}
using U = uint32_t;
inline U scramble(U v) {
    v ^= v >> 16;
    v *= 0x7feb352dU;
    v ^= v >> 15;
    v *= 0x846ca68bU;
    return v ^ (v >> 16);
}
constexpr U ax = 0xcd47ae65U, ay = 0x9e3779b9U, az = 0x85ebca6bU;
inline double noise(U x) { return int32_t(scramble(x)) * (1. / 2147483648.); }
inline double noise(V p, double scale, U seed = 1) {
    p = p * (1 / scale);
    int i = floor(p.x), j = floor(p.y), k = floor(p.z);
    double x = smooth(p.x - i), y = smooth(p.y - j), z = smooth(p.z - k);
    U h = i * ax + j * ay + k * az + seed * 33749u;
    auto plane = [&](U v) {
        return mix(mix(noise(v), noise(v + ax), x), mix(noise(v + ay), noise(v + ay + ax), x), y);
    };
    return mix(plane(h), plane(h + az), z);
}
double fb(V p, double scale, int n, U seed = 3, double decay = .55) {
    double a = 1, val = 0;
    for (int i = 0; i < n; ++i, a *= decay, scale *= .493)
        val += a * noise(p, scale, seed + i * 19);
    return val;
}
struct Cell {
    double gap, age, tilt;
};
// Differential motion between two nearby fracture fronts. The warped coordinates
// and independent populations on alternate age layers keep contacts irregular.
Cell cell(double x, double y, U seed) {
    int i = floor(x), j = floor(y);
    double one = 10, two = 10, age = 0, tilt = 0;
    for (int b = j - 1; b <= j + 1; b++)
        for (int a = i - 1; a <= i + 1; a++) {
            U m = a * ax + b * ay + seed;
            double dx = x - a - .5 - .47 * noise(m), dy = y - b - .5 - .47 * noise(m + 1);
            double r = dx * dx + dy * dy;
            if (r < one) {
                two = one;
                one = r;
                age = noise(m + 2);
                tilt = dx * noise(m + 3) + dy * noise(m + 4);
            } else if (r < two)
                two = r;
        }
    return {sqrt(two) - sqrt(one), age, tilt};
}
enum Kind { BAND, SUTURE, LEAD, TWIN, RIB, CUT, SLIVER, CRUSH, PLATE, ROCK };
vector<string> kinds = {"band", "suture", "lead", "twin", "rib", "cut", "sliver", "crush", "plate", "rock"};
struct Seg {
    V a, d, side;
    double l, u;
};
struct Path {
    Kind kind;
    bool closed;
    double w, strength, total = 0;
    V anchor, east, north;
    vector<V> points;
    vector<Seg> seg;
    bool inside(V p) const {
        p = p - anchor;
        double x = p.dot(east), y = p.dot(north);
        bool in = false;
        V a = points.back();
        for (V b : points) {
            if ((a.y > y) != (b.y > y) && x < a.x + (b.x - a.x) * ((y - a.y) / (b.y - a.y)))
                in = !in;
            a = b;
        }
        return in;
    }
};
vector<Path> paths;
struct Group {
    int id;
    vector<int> which;
};
using Bin = vector<Group>;
constexpr int N = 34;
Bin bins[N * N * N];
int ix(double x) { return clamp(int((x + R) * (.5 * N / R)), 0, N - 1); }
int binid(V p) { return ix(p.x) + N * (ix(p.y) + N * ix(p.z)); }
void load(string file) {
    ifstream f(file);
    string kind;
    double w, st;
    int closed, n;
    while (f >> kind >> closed >> w >> st >> n) {
        Kind k = Kind(find(kinds.begin(), kinds.end(), kind) - kinds.begin());
        Path path{k, bool(closed), w, st};
        vector<V> knots;
        V c{};
        for (int i = 0; i < n; i++) {
            double a, b;
            f >> a >> b;
            knots.push_back(xyz(a, b) * R);
            c = c + knots.back();
        }
        path.anchor = c.unit() * R;
        path.east = V{0, 0, 1}.cross(path.anchor).unit();
        path.north = path.anchor.unit().cross(path.east);
        vector<V> smoothPath;
        for (int i = 0; i < n; i++) {
            V b = knots[i], v = b - path.anchor;
            path.points.push_back({v.dot(path.east), v.dot(path.north), 0});
            if (closed || i == n - 1) {
                smoothPath.push_back(b);
                continue;
            }
            V a = knots[max(i - 1, 0)], d = knots[min(i + 2, n - 1)], end = knots[i + 1];
            int m = clamp(int(ceil((end - b).len() / 58)), 3, 80);
            for (int j = 0; j < m; j++) {
                double t = double(j) / m, h = t * t;
                V p = b + (end - a) * (.5 * t * (1 - t) * (1 - t)) + (end - b) * (h * (3 - 2 * t)) +
                      (d - b) * (.5 * h * (t - 1));
                smoothPath.push_back(p.unit() * R);
            }
        }
        if (closed)
            smoothPath.push_back(knots[0]);
        for (size_t i = 1; i < smoothPath.size(); ++i) {
            V a = smoothPath[i - 1], d = smoothPath[i] - a;
            double l = d.len();
            if (l < 1e-6)
                continue;
            path.seg.push_back({a, d * (1 / l), a.cross(d).unit(), l, path.total});
            path.total += l;
        }
        int id = int(paths.size());
        paths.push_back(path);
        double margin = closed ? 850 : (k <= LEAD ? w * 3.5 + 250 : 4 * w + 150);
        for (int j = 0; j < int(path.seg.size()); j++) {
            auto &e = path.seg[j];
            V mid = e.a + e.d * (.5 * e.l);
            double r = margin + .51 * e.l;
            for (int z = ix(mid.z - r); z <= ix(mid.z + r); z++)
                for (int y = ix(mid.y - r); y <= ix(mid.y + r); y++)
                    for (int x = ix(mid.x - r); x <= ix(mid.x + r); x++) {
                        auto &bin = bins[x + N * (y + z * N)];
                        if (bin.empty() || bin.back().id != id)
                            bin.push_back({id, {}});
                        bin.back().which.push_back(j);
                    }
        }
    }
    if (paths.empty())
        throw runtime_error("No controls loaded");
}
struct Hit {
    double v = 1e6, u = 0, signedV = 0;
};
Hit closest(const Path &path, const Group &g, V p) {
    double best = 1e18, u = 0, side = 0;
    for (int i : g.which) {
        const auto &e = path.seg[i];
        V a = p - e.a;
        double t = clamp(a.dot(e.d), 0., e.l);
        V q = a - e.d * t;
        double d = q.dot(q);
        if (d < best) {
            best = d;
            u = t + e.u;
            side = a.dot(e.side);
        }
    }
    double b = sqrt(best);
    return {b, u, side >= 0 ? b : -b};
}
struct Sample {
    float r, g, b, height, rough, lead, crush, rock, crack;
};
const V plain = {185, 199, 215}, blue = {59, 74, 93}, white = {225, 232, 241}, ink = {42, 44, 48};
const V anchor = xyz(-46.33, 5.397) * R, east = V{0, 0, 1}.cross(anchor).unit(),
        north = anchor.unit().cross(east);
Sample terrain(V p) {
    V v = p - anchor;
    double x = v.dot(east), y = v.dot(north);
    const double large = fb(p, 1580, 5, 90), mid = fb(p, 253, 5, 72), small = fb(p, 22, 5, 69),
                 grain = fb(p, 3.8, 4, 31);
    double a = noise(p, 74, 11), b = noise(p, 36, 87), c = noise(p, 9, 28);
    double swell = fb(p, 500, 4, 301);
    double fleck = fb({p.x + 12 * mid, p.y + 15 * a, p.z * 4 + 24 * mid}, 48, 5, 415);
    double grain2 = fb({p.x * 2 + mid * 8, p.y, p.z * 4 + small * 1.3}, 7, 3, 76);
    double trace = s(.1, .0, abs(fleck)) * .4 + s(.04, .0, abs(grain2)) * .5;
    double flake = fb({p.x + .8 * small, p.y * 2.2 + 1.7 * a, p.z * 5 + 3 * b}, 19, 4, 691);
    double frost = tent(flake * 10) * s(.6, -.12, small);
    double old = large * 4.5 + mid * 2.3 + small * 1.25 + grain * 1.1 + fleck * .7 + trace * 4 +
                 grain2 * 1.7 + 5 * frost;
    V rgb = plain + V{1.16, 1, .72} * old;
    double h = 63 * swell + 18 * large + 11 * mid + 5 * small + 2.6 * grain + grain2 * 1.4;
    double rough = .755 + .043 * large + .033 * mid + .043 * grain + .022 * grain2;
    // A little wind-polished texture crosses broad plates. There is no solar term.
    double hair = tent((fleck + .28 * small + .065 * grain2) * 23.) * s(.0, .55, mid + .23 * a);
    rgb = rgb + V{1, 1, 1} * (hair * 11 + 1.45 * flake);
    double ground = h;
    double band = 0, crush = 0, rock = 0, crack = 0, cut = 0, lip = 0;
    const auto &bin = bins[binid(p)];
    if (!bin.empty()) {
        double notch = fb(p, 95, 7, 129, .61), scratch = fb(p, 17, 5, 419, .61);
        double fract = fb(p, 5.5, 4, 12, .68);
        double warp = 20 * notch + 4.2 * scratch + 1.4 * fract;
        double lx = x + 2.8 * small + .7 * grain + 6 * notch, ly = y + 1.4 * scratch + 2 * b + 7 * a;
        for (const auto &g : bin) {
            const auto &f = paths[g.id];
            Hit z = closest(f, g, p);
            double d = z.v, w = f.w, t = f.strength;
            if (f.closed) {
                if (d > 720)
                    continue;
                double sd = f.inside(p) ? -d : d;
                if (f.kind == ROCK) {
                    double r = sd + (4.8 * scratch + 2.4 * grain2 + 1.1 * fract + 6 * notch) * t;
                    if (r > 120)
                        continue;
                    double basalt = s(4., -2, r) * t, rim = s(80, 0, abs(r - 9));
                    Cell brash = cell((lx - .34 * ly) / 38, (ly + .25 * lx) / 59, 275);
                    double split = s(.089, .009, brash.gap);
                    double bar = s(90., 21., r) * s(0., 19., r);
                    double shoal = bar * s(.32, .87, brash.age + .4 * small + .24 * fract);
                    basalt = max(basalt, shoal * s(.03, .35, brash.gap) * .51);
                    rgb = mix(rgb, V{116, 134, 145}, split * bar * .79);
                    double spine = abs(2.2 * small + grain + grain2 + 1.5 * notch);
                    double top = s(12, -84, r);
                    double shade = 8 * grain2 + 7 * grain + 10 * b + 5 * spine + 4 * small;
                    rgb = mix(rgb, white, rim * .49 * (1 - split));
                    rgb = mix(rgb, ink + V{1, .96, .89} * shade, sat(basalt * 1.35));
                    h += t * (rim * 22 + top * (410 + 126 * small + 78 * grain + 46 * spine + 280 * notch) +
                              basalt * (42 * grain2 + 20 * fract));
                    rough = mix(rough, .86 + .055 * grain, basalt);
                    rock = max(rock, basalt);
                } else if (f.kind == CRUSH) {
                    double r = sd + warp * 1.05;
                    if (r > 164)
                        continue;
                    // Older raft fragments under a finer second generation. Local cross-strain
                    // intensifies at the outer edge and in both tapered ends of the pressure belt.
                    double main = s(55, -142, r);
                    double u = lx - .41 * ly, vv = ly + .41 * lx;
                    double q = (ly - 90) / 1090.;
                    double k = (1 + .72 * sq(q));
                    Cell tile = cell(u * k / 88, vv * (1 + .41 * q * q) / 151, 103);
                    Cell chip = cell((lx - .68 * ly) / 33, (ly + lx * .68) / 69, 50);
                    Cell grit = cell((x + 1.7 * small - .47 * y) / 14, (y + .6 * grain + .47 * x) / 26, 75);
                    double inside = s(.023, .107, tile.gap + .013 * fract + .018 * small);
                    double shear = s(.8, .23, main + .38 * tile.age + .09 * grain - .38 * sq(q));
                    double rubble = s(.32, .039, tile.gap + .056 * small) * s(-.35, .39, chip.age + .24 * b);
                    double chipbody = s(.023, .17, chip.gap + .015 * fract + .033 * b);
                    double sub = s(.092, .28, grit.gap + .06 * fract);
                    double crushed = sat(shear + rubble);
                    double plates = mix(inside, chipbody, crushed);
                    double rim = mix(tent((tile.gap - .119) / .042), tent((chip.gap - .17) / .08), crushed);
                    double splinter = s(.14, .81, grit.age + .33 * small - .22 * chip.age) * sub;
                    double sprinkle = s(.1, .7, chip.age + .36 * grit.age + .4 * c);
                    double amount = s(67, -108, r + 26 * tile.age) + s(144, -42, r) * sprinkle;
                    amount = sat(amount);
                    double val =
                        mix(28 * tile.age + 24 * tile.tilt, 35 * chip.age + 11 * chip.tilt, crushed) +
                        6 * grain2 + 6 * small + 4 * grain + rim * 24;
                    V slab = V{201, 212, 223} + V{1, .88, .72} * val;
                    V base = V{100, 119, 140} + V{1, 1, 1} * (12 * small + 12 * grain + 12 * grain2);
                    V stack = mix(base, slab, plates);
                    stack = mix(stack, white, splinter * (1. - .8 * plates));
                    rgb = mix(rgb, stack, amount);
                    rgb = mix(rgb, white, splinter * s(160., -41., r) * s(-105., 45., r) * .85);
                    h += amount * (16 + 30 * plates + 28 * rim + 19 * tile.tilt + 6 * grain2 + 5 * fract +
                                   12 * tile.age + 9 * chip.age + 6 * splinter);
                    // New, thin plates caught in the much wider pockets of refrozen ice.
                    Cell jam = cell((x - .59 * y + .58 * grain) / 6., (y + .59 * x + .55 * fract) / 11., 705);
                    double lobe = s(.91, .18, plates) * s(.1, .64, jam.age + .35 * grain + .24 * small) *
                                  s(.03, .21, jam.gap) * amount;
                    rgb = mix(rgb, V{202, 215, 227}, lobe * .76);
                    h += lobe * (9 + 6 * jam.tilt);
                    rough = mix(rough, .62 + .22 * plates + .047 * grain + .06 * chip.age, amount);
                    crush = amount;
                } else {
                    bool free = f.kind == SLIVER;
                    double r = sd + 2.8 * scratch + 1.5 * grain + .69 * fract + 8 * notch;
                    if (r > 42)
                        continue;
                    double shoulder = s(17, 2, abs(r)), gutter = s(12, 1, abs(r - 5));
                    double surface = s(3, -4, r) * t;
                    double rim = s(15, 1, abs(r + 7));
                    V body = free ? V{137, 152, 170} + V{58, 57, 55} * s(.72, .94, t) : V{220, 228, 237};
                    Cell lath = cell((lx - .52 * ly) / 19, (ly + .52 * lx) / 41, 810);
                    auto ice =
                        cell((x - .43 * y + .32 * fract) / 4.6, (y + .43 * x + .36 * grain2) / 8.7, 779);
                    double lace = s(.04, .21, ice.gap) * s(-.21, .68, ice.age + .48 * scratch) * gutter;
                    double chip = shoulder * s(.02, .28, lath.gap) * s(.0, .55, lath.age + fract * .28);
                    rgb = mix(rgb, V{83, 100, 117}, gutter * .83);
                    rgb = mix(rgb,
                              body + V{1, 1, 1} * (2 * large + 3 * small + 3 * grain + 1.8 * grain2 +
                                                   19 * rim + 4 * b + 4 * frost),
                              surface);
                    rgb = mix(rgb, white, chip * .76);
                    double vein = tent((r - 3.6 + .65 * fract) / 1.1);
                    rgb =
                        mix(rgb, V{186, 201, 215} + (V{1, 1, 1} * (23 * ice.tilt + 12 * grain)), lace * .78);
                    rgb = mix(rgb, V{92, 119, 144}, vein * .47);
                    double thin = tent((r + 2.1 + .4 * fract) / 2.15);
                    rgb = mix(rgb, white, thin * .42);
                    h = mix(h, ground + (free ? -6. : 51.) + b * 4 + grain * 2, surface) +
                        shoulder * (16 + 8 * grain + 4 * grain2) - gutter * 19 + 15 * rim + chip * 16 +
                        lace * 7 - 7 * vein + thin * 9;
                    rough = mix(rough, .769 + .035 * grain + .06 * rim, surface);
                    if (!free)
                        crush = max(crush, surface);
                }
                continue;
            }
            if (d > 3.4 * w + 127)
                continue;
            double end = min(z.u, f.total - z.u);
            double taper = s(0., min(f.total * .26, 5 * w + 533.), end);
            double side = z.signedV;
            if (f.kind == TWIN || f.kind == RIB) {
                double r = side + warp * .52 + 13 * mid;
                double delta = f.kind == TWIN ? abs(r) - w * (.38 + .09 * mid) : r;
                double ridge = tent(delta / (w * .29)), low = tent((delta + w * .28) / (.36 * w));
                double fade = taper * t * sat(.87 + .24 * mid + .22 * small);
                double fine = tent(delta / 3.7);
                rgb = rgb + V{1, .94, .8} * (fade * (15 * ridge + 12 * fine - 10 * low));
                h += fade * (ridge * (45 + 24 * grain) + 19 * fine - 24 * low);
                rough += .075 * ridge * fade;
            } else if (f.kind == CUT) {
                double j = side + warp * .18 + .30 * fract;
                w *= .56 + .17 * mid + .1 * b;
                double core = .72 * s(.85, .28, abs(j) / w) + .39 * tent(j / (.24 * w)),
                       fringe = tent((abs(j) / w - 1.05) / .53);
                cut = max(cut, core * taper * t);
                lip = max(lip, fringe * taper * t);
            } else {
                if (taper <= 0)
                    continue;
                bool active = f.kind == BAND;
                double flow = z.u,
                       dist = side + 6 * notch + 1.15 * scratch + .38 * fract + 28 * mid + 3 * small;
                double span = w * (.69 + .31 * taper) * (1 + .08 * swell + .09 * mid + .045 * notch);
                // Shear fans out at the jog and narrows on the unconfined reaches.
                if (active)
                    span *= 1. - .135 * s(1550., 2960., v.len());
                double stripe = dist / span;
                if (abs(stripe) > 2.91)
                    continue;
                V coords = {flow * .095, dist, 85.9};
                double thread = fb(coords, 39, 5, 132, .54);
                double line = fb(coords, 10.5, 4, 349, .55);
                double film = s(.12, .0, abs(thread + .27 * line));
                double run = abs(stripe + .045 * thread + .019 * line);
                double dark = s(1.24, .79, run), transition = s(1.96, 1.64, run);
                double cutbank = s(.74, 1.17, run) * transition;
                double matte = .57 * dark + .43 * transition;
                double lift = 0;
                V fresh = blue + V{1.1, 1, .96} * (25 * thread + 12 * line + 4 * small + 5 * grain +
                                                   33 * film + 6 * mid + 5);
                V older = V{112, 128, 145} + V{1, 1, 1} * (11 * small + 5 * grain + 7 * line);
                // Narrow inherited belts taper, overlap and disappear into older gray refreeze.
                double stringer = s(.22, .0, abs(line - .3 * thread)) * s(-.45, .21, small + .58 * mid);
                double rake = tent((dist - 55 * thread - 66 * mid + 14 * line) / 4.);
                double lamina =
                    s(.25, .57, thread + .2 * grain) * s(.05, .55, line) * s(.1, .5, mid + .48 * small);
                fresh = fresh - V{11, 12, 12} * s(1.25, .5, run);
                fresh = mix(fresh, V{158, 175, 189}, .32 * stringer + .23 * rake + .35 * lamina);
                double sail = 0, luster = 0;
                if (run > .24 && run < 2.79) {
                    double sx = flow + 6 * small + 16 * notch, sy = side + 4 * scratch + 4 * notch;
                    auto cl = cell((sx + .85 * sy) / 213., (sy - .041 * sx) / 89., 81);
                    auto cl2 = cell((sx - .7 * sy) / 159., sy / 70., 402);
                    double pocket = s(.32, 1.10, run) * s(1.98, 1.65, run + .195 * cl.age + .04 * small);
                    double e = cl.gap + .023 * line;
                    sail = s(.02, .112, e) * pocket;
                    luster = tent((e - .114) / .058) * pocket;
                    double pressure = tent((e - .049) / .036) * pocket;
                    double frostline = tent((run + .25 * cl.age - 1.76) / .073) * pocket;
                    V sheet = V{140, 153, 166} + V{1, .91, .85} * (42 * cl.age + 21 * cl.tilt + 6 * grain +
                                                                   6 * line + 29 * luster);
                    older = mix(older, sheet, sail);
                    double chips = s(.06, .17, cl2.gap) * s(.09, .58, cl2.age + .13 * line) *
                                   s(.69, 1.19, run) * s(2.08, 1.69, run);
                    auto cl3 = cell((sx - 1.83 * sy) / 102., sy / 24., 192);
                    double slat = s(.04, .17, cl3.gap) * s(.0, .67, cl3.age + .46 * small) *
                                  s(.45, 1.02, run) * s(1.93, 1.27, run);
                    older =
                        mix(older, V{154, 167, 181} + V{1, 1, 1} * (30 * cl2.age + 9 * line), chips * .85);
                    older =
                        mix(older, V{100, 121, 139} + V{1, 1, 1} * (39 * cl3.tilt + 22 * grain + 17 * line),
                            slat * .74);
                    older = older + V{1, 1, 1} * (45 * frostline + 22 * luster - 11 * pressure);
                    lift = pocket * (21 * cl.tilt + 15 * cl.age + 22 * luster + 7 * grain2 + 15 * frostline);
                    transition = max(chips * .94, max(transition * (1. - .29 * s(.97, 1.95, run)), pocket));
                    dark *= 1 - sail * .79;
                }
                double blend = taper * t * (active ? 1 : .79);
                V young = mix(older, fresh, dark);
                rgb = mix(rgb, young, blend * transition);
                band = max(band, blend * transition);
                double elev = -75 * matte + 11 * thread + 4 * line + lift +
                              cutbank * (19 + 9 * grain2 + 14 * grain) + 7 * film;
                h += elev * blend * transition;
                rough = mix(rough, .585 + .045 * thread + .044 * line + .16 * sail + .08 * cutbank,
                            blend * transition);
            }
        }
    }
    rgb = mix(rgb, ink + V{8, 18, 29}, cut * (.49 + .23 * band + .05 * small)) + V{1, 1, 1} * (lip * 26);
    h += lip * 11 - cut * 31;
    rough += lip * .1 - cut * .16;
    crack = cut;
    return {float(rgb.x), float(rgb.y), float(rgb.z), float(h),    float(rough),
            float(band),  float(crush), float(rock),  float(crack)};
}

// Raw striped output, 9 interleaved floats per point.
int main(int argc, char **argv) {
    if (argc != 9)
        return 1;
    load(argv[1]);
    int w = stoi(argv[3]), threads = stoi(argv[4]);
    double lon = stod(argv[5]), lat = stod(argv[6]), span = stod(argv[7]);
    int samples = stoi(argv[8]);
    if (threads < 1 || w < 8 || (samples != 1 && samples != 4))
        return 1;
    int h = span ? w : w / 2;
    V o = xyz(lon, lat), e = V{0, 0, 1}.cross(o).unit(), n = o.cross(e);
    ofstream out(argv[2], ios::binary);
    if (!out)
        return 2;
    atomic<int> next{0};
    vector<thread> pool;
    int block = 96;
    vector<Sample> data(w * block);
    for (int st = 0; st < h; st += block) {
        int rows = min(block, h - st);
        next = 0;
        pool.clear();
        for (int a = 0; a < threads; a++)
            pool.emplace_back([&] {
                while (true) {
                    int row = next++;
                    if (row >= rows)
                        return;
                    for (int i = 0; i < w; i++) {
                        Sample value{};
                        for (int k = 0; k < samples; k++) {
                            double dx = samples == 1 ? .5
                                                     : (k == 0   ? .125
                                                        : k == 1 ? .375
                                                        : k == 2 ? .625
                                                                 : .875);
                            double dy = samples == 1 ? .5
                                                     : (k == 0   ? .625
                                                        : k == 1 ? .125
                                                        : k == 2 ? .875
                                                                 : .375);
                            double u = (i + dx) / w - .5, v = .5 - (row + st + dy) / h;
                            V p = span ? (o + (e * u + n * v) * (span / R)).unit() : xyz(360 * u, 180 * v);
                            auto f = terrain(p * R);
                            if (samples == 1)
                                value = f;
                            else {
                                value.r += f.r * .25;
                                value.g += f.g * .25;
                                value.b += f.b * .25;
                                value.height += f.height * .25;
                                value.rough += f.rough * .25;
                                value.lead += f.lead * .25;
                                value.crush += f.crush * .25;
                                value.rock += f.rock * .25;
                                value.crack += f.crack * .25;
                            }
                        }
                        data[row * w + i] = value;
                    }
                }
            });
        for (auto &t : pool)
            t.join();
        out.write(reinterpret_cast<const char *>(data.data()), sizeof(Sample) * w * rows);
        if (!out)
            return 3;
    }
    return 0;
}
