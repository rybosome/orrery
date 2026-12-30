// Last Light. Horizontal kilometres. v increases toward the observer.
// Control chains place terrain in an oblique plan sketch, before heights, weathering or collapse.
#include <algorithm>
#include <array>
#include <cmath>
#include <cstdio>
#include <cstdlib>
#include <cstdint>
#include <fstream>
#include <random>
#include <thread>
#include <vector>
using namespace std;
constexpr double R = 4817, PI = 3.141592653589793, rad = PI / 180;
constexpr double tilt = 29, bearing = 62, width = 85, pp = 1536. / width, vp = pp * .48480962024633706;
double sat(double x) { return clamp(x, 0., 1.); }
double ss(double x) {
    x = sat(x);
    return x * x * (3. - 2 * x);
}
double smooth(double a, double b, double x) { return ss((x - a) / (b - a)); }
double sq(double x) { return x * x; }
double hill(double x) { return exp(-x * x); }
double lerp(double a, double b, double t) { return a + (b - a) * t; }
double loft(double x, double y, double k = .27) {
    return max(x, y) + k * .25 * sq(max(0., 1. - abs(x - y) / k));
}
uint32_t hash2(int a, int b) {
    uint32_t k = uint32_t(a) * 0x82b4fd71u + uint32_t(b) * 0x45913f23u;
    k = (k ^ (k >> 16)) * 0x7feb352du;
    k = (k ^ (k >> 15)) * 0x846ca68bu;
    return k ^ (k >> 16);
}
double h(int a, int b) { return (double)hash2(a, b) * 4.656612873077393e-10 - 1.; }
double n(double x, double y) {
    int i = floor(x), j = floor(y);
    double a = ss(x - i), b = ss(y - j);
    return lerp(lerp(h(i, j), h(i + 1, j), a), lerp(h(i, j + 1), h(i + 1, j + 1), a), b);
}
double fb(double x, double y, double k, int m, double fall = .54) {
    x = x / k + 35.45;
    y = y / k + 143.13;
    double total = 0, amp = 1;
    for (int i = 0; i < m; i++) {
        total += amp * n(x, y);
        double a = x;
        x = 1.61 * a + 1.27 * y + 32.67;
        y = 1.27 * a - 1.61 * y + 11.61;
        amp *= fall;
    }
    return total;
}
struct Pt {
    double x, y;
};
struct Chain {
    vector<Pt> v;
    double y(double t) const {
        if (t < v.front().x)
            return v.front().y;
        for (int i = 1; i < (int)v.size(); i++) {
            if (t > v[i].x)
                continue;
            auto a = v[i - 1], b = v[i];
            double f = (t - a.x) / (b.x - a.x);
            return lerp(a.y, b.y, lerp(f, ss(f), .33));
        }
        return v.back().y;
    }
    double inside(double x, double y) const {
        bool in = false;
        double r = 1e9;
        for (int i = 0, j = v.size() - 1; i < (int)v.size(); j = i++) {
            auto a = v[i], b = v[j];
            double dx = b.x - a.x, dy = b.y - a.y;
            if ((a.y > y) != (b.y > y) && x < a.x + dx * (y - a.y) / dy)
                in = !in;
            double t = sat(((x - a.x) * dx + (y - a.y) * dy) / (dx * dx + dy * dy));
            r = min(r, sq(x - a.x - t * dx) + sq(y - a.y - t * dy));
        }
        return (in ? 1. : -1.) * sqrt(r);
    }
};
// Crest station v -> u, fragmented eastern rim and splinter behind it
Chain wall{{{-150, 1724},
            {65, 1510},
            {150, 1465},
            {185, 1488},
            {286, 1434},
            {340, 1378},
            {383, 1383},
            {455, 1328},
            {546, 1223},
            {598, 1188},
            {654, 1155},
            {704, 1122},
            {766, 992},
            {828, 898},
            {900, 825},
            {951, 828},
            {1026, 725},
            {1164, 566},
            {1275, 479}}};
Chain secondary{{{-150, 2103},
                 {205, 1735},
                 {346, 1659},
                 {510, 1388},
                 {643, 1284},
                 {733, 1190},
                 {852, 1120},
                 {921, 961},
                 {967, 913},
                 {1080, 734},
                 {1230, 680}}};
// u -> v. Narrow projecting buttress and distant scarps
Chain spur{{{600, 668},
            {660, 654},
            {730, 636},
            {805, 609},
            {851, 588},
            {917, 578},
            {979, 574},
            {1040, 573},
            {1092, 554},
            {1155, 539},
            {1209, 507},
            {1250, 495},
            {1310, 490},
            {1491, 416}}};
Chain shoulder{{{587, 0},
                {646, .15},
                {758, 1.23},
                {843, 1.82},
                {976, 2.65},
                {1040, 2.79},
                {1127, 3.27},
                {1229, 4.42},
                {1440, 5.84}}};
Chain rear{{{-255, 934},
            {-32, 808},
            {106, 736},
            {266, 667},
            {350, 621},
            {414, 544},
            {485, 485},
            {603, 406},
            {683, 410},
            {767, 425},
            {861, 399},
            {1011, 321},
            {1102, 290},
            {1198, 264},
            {1276, 191},
            {1406, 115},
            {1657, 4}}};
Chain crown{{{-255, 493},
             {-42, 361},
             {80, 301},
             {230, 255},
             {428, 113},
             {504, 78},
             {706, 72},
             {910, -31},
             {1025, -54},
             {1430, -71}}};
Chain nearRim{{{-220, 960},
               {65, 861},
               {224, 766},
               {317, 721},
               {449, 700},
               {525, 724},
               {639, 771},
               {732, 756},
               {796, 786},
               {905, 805},
               {1014, 900},
               {1190, 986}}};
Chain low{{{-50, 1157}, {146, 986}, {285, 916}, {450, 786}, {578, 770}, {668, 827}, {758, 850}, {909, 1003}}};
// Inventory prior to local slope, impact disturbance and shelter.
Chain twoArms{{{384, 650}, {407, 622}, {449, 618}, {476, 598}, {523, 596}, {544, 577}, {535, 549},
               {578, 553}, {672, 540}, {706, 517}, {778, 488}, {877, 510}, {906, 529}, {831, 586},
               {764, 628}, {681, 655}, {824, 685}, {893, 700}, {849, 727}, {812, 720}, {779, 757},
               {697, 779}, {580, 773}, {453, 716}, {454, 670}, {393, 663}}};
Chain flank{{{-224, 626},
             {-61, 479},
             {51, 460},
             {99, 517},
             {251, 549},
             {216, 588},
             {119, 611},
             {24, 645},
             {-50, 736}}};
struct Cell {
    float height, deposit, rock, rough, ice, mask;
};
struct Node {
    float x, y, z, r, g, b, f;
};
vector<Cell> mesh;
int nx, ny, threads;
double sx, sy;
int ix(int i, int j) { return i + j * nx; }
double X(int i) { return -48 + i * sx; }
double Y(int j) { return -75 + j * sy; }
template <class F> void each(F f) {
    vector<thread> ts;
    for (int a = 0; a < threads; a++)
        ts.emplace_back([&, a]() {
            for (int j = a; j < ny; j += threads)
                for (int i = 0; i < nx; i++)
                    f(i, j, mesh[ix(i, j)]);
        });
    for (auto &t : ts)
        t.join();
}
double shelf(double d, double front, double back) {
    return d > 0 ? exp(-pow(d / back, 1.14)) : pow(ss(1. + d / front), 1.45);
}
void surface(int i, int j, Cell &c) {
    double x = X(i), y = Y(j);
    double uc = x * pp + 768, vc = 512 - y * vp;
    double roll = fb(x, y, 11, 6), grain = fb(y, -x, 1.7, 5, .61), coarse = fb(x + 21, y - 47, 6.3, 6);
    double u = uc + 14 * roll + 1.64 * grain, v = vc + 6.4 * coarse + 1.03 * grain;
    double d = (u - wall.y(v)) / pp;
    double dd = (u - secondary.y(v)) / pp;
    double flake = .089 * coarse + .052 * grain;
    double plateau = 6.25 + .154 * roll + .15 * fb(x, y, 20, 4);
    double main = plateau * shelf(d, 10.15 + 1.9 * roll, 110) + flake * hill(d / 5);
    main = loft(main, (6.31 + .145 * roll + .096 * coarse) * shelf(dd, 21, 63), .13);
    double eastShore = ss((d - .42) / 4.);
    double back = (rear.y(u) - v) / vp;
    double debris = (crown.y(u) - v) / vp;
    double west = (4.17 + .53 * roll + .30 * coarse - .39 * hill((u - 280) / 97)) *
                  shelf(back, 12.1 + coarse * 1.9 + 1.6 * roll, 39);
    west = loft(west, (5.97 + .55 * roll) * shelf(debris, 17, 38), .49);
    double apron = (12.64 + .36 * coarse + .6 * roll) *
                   smooth(16, 39, y + x * .09 - 1.87 * roll - 1.63 * coarse) *
                   smooth(39, 12, x + 1.06 * roll - .875 * max(0., y - 31));
    west = loft(west, apron, .24);
    double rib = (spur.y(u) - v) / vp;
    double knob = shoulder.y(u) * 1.28;
    double wedge = knob * shelf(rib, 3.3 + knob * 1.65, 1.4 + knob * .29);
    wedge *= smooth(-.65, .65, knob);
    wedge += knob * .205 * shelf(rib + 2.3, 1.8, 3.4) * hill((u - 964) / 167);
    double along = (v - nearRim.y(u)) / vp;
    double step = (v - low.y(u)) / vp;
    double lip = (3.72 + .29 * coarse + .31 * roll) * shelf(along, 3.3, 19.4);
    lip *= .51 + .49 * hill((u - 486) / 592);
    lip = loft(lip, (1.97 + .28 * roll) * shelf(step, 6.1, 18.), .43);
    double land = loft(loft(main, west, .65), loft(wedge, lip, .22), .28);
    land += (.113 * roll + .047 * coarse) * (1 - .67 * eastShore);
    // A terminal sliver of exposed stone. A second tilted stratum breaks over the crest.
    land += .623 * hill(d / (d > 0 ? 1.29 : 3.3)) * (.93 + .17 * grain + .32 * roll);
    land += .168 * hill(dd / (dd > 0 ? 1.49 : 3.2)) * (.91 + .26 * grain + .18 * roll);
    double scar = max(max(hill(back / 3.8), hill(along / 3.1)),
                      max(hill(d / 4.), hill(rib / 2) * smooth(630, 1060, u)));
    double faults = fb(x + y * .33 - .48 * grain, y - x * .25, 2.9, 5, .58);
    double joint = abs(fb(2.6 * x + 1.1 * y + .84 * coarse, .4 * y - .43 * x + .32 * roll, 2.13, 4, .5));
    double spall = (.099 * faults + .051 * grain + .099 * joint - .061) * scar;
    land += spall + (1 - .65 * eastShore) * (.063 * fb(x + 27, y - 356, 3.1, 6, .56) + .009 * grain) *
                        (.31 + .47 * smooth(.1, 2, land));
    land += (1 - .56 * eastShore) * .014 * fb(x * 1.35 - y * .26, y * 1.06, 0.52, 4, .63) * (.91 + scar);
    double fu = uc + 19 * fb(x + 7, y, 3, 6, .65) + 5.2 * grain,
           fv = vc + 9 * fb(y - 9, x, 2.15, 6, .66) + 4.6 * grain;
    double field = max(twoArms.inside(fu, fv), flank.inside(fu, fv - 2));
    if (x < -22) {
        double pocket = smooth(-95, 11, flank.inside(u + 21, v - 17)) * smooth(-22, -32, x);
        land = lerp(land, min(land, .145 + .094 * coarse + .061 * grain), pocket);
    }
    double basin = smooth(-6, 4, field) * smooth(.58, .22, land) * smooth(.13, -.26, wedge - .28);
    c.height = land - (x * x + y * y) / (2 * R);
    c.deposit = basin;
    c.rock =
        clamp(.073 + .009 * roll + .008 * faults + .011 * grain + .006 * coarse + .009 * scar, .033, .13);
    c.rough = scar;
    c.ice = clamp(.526 + .093 * roll + .182 * grain + .089 * coarse + .168 * fb(x - 17, y + .34, .35, 4, .71),
                  .095, .76);
}
// Each operation overwrites part of earlier relief and exposes some darker substrate.
void marks() {
    mt19937 rng(138119);
    auto f = [&]() { return rng() / 4294967296.; };
    auto impact = [&](double x, double y, double r, double worn) {
        int a = (x + 48) / sx, b = (y + 75) / sy, m = ceil(2 * r / sx) + 1, nm = ceil(2 * r / sy) + 1;
        if (a < 0 || b < 0 || a >= nx || b >= ny)
            return;
        double mid = mesh[ix(a, b)].height;
        double ellipt = .97 + .08 * f();
        for (int j = max(0, b - nm); j < min(b + nm, ny); j++)
            for (int i = max(0, a - m); i < min(a + m, nx); i++) {
                double dx = (X(i) - x) / r, dy = (Y(j) - y) / r, z = dx * dx + sq(ellipt * dy);
                if (z > 3.8)
                    continue;
                double t = sqrt(z) * (1. + (.015 + .034 * worn) * fb(x + dx, y + dy, 1, 4));
                auto &c = mesh[ix(i, j)];
                double bowl = (1. - smooth(.14, 1.05, t)), ring = hill((t - .993) / (.17 + .16 * worn));
                double e = smooth(1.92, 1., t);
                c.height = lerp(c.height, mid, .25 * bowl * (1 - worn)) +
                           (r * (1. - .71 * worn)) * (-.197 * bowl + .041 * ring + .022 * e);
                c.rock *= 1. + (1. - worn) * (.18 * ring - .06 * bowl);
                c.ice *= 1. - (1. - worn) * (.28 * ring + .14 * e);
                c.deposit *= 1. - (1. - worn) * .74 * ring;
            }
    };
    for (int k = 0; k < 71; k++) {
        double cx = -51 + 112 * f(), cy = -77 + 154 * f(), radius = .84 + 2.5 * f(), wear = .75 + .41 * f();
        impact(cx, cy, radius, min(1., wear));
    }
    impact(34.45, -30.65, .89, .14);
    impact(37.45, -16.2, .6, .23);
    impact(-14.4, 38.5, 1.44, .57);
    impact(-21.5, 26.3, 2.85, .64);
    impact(-27.2, 17.6, .93, .31);
    impact(-23.3, 12.22, 1.83, .34);
    impact(-39.1, 33.8, 1.07, .61);
    impact(-29.2, -37.2, 1.86, .44);
    impact(-25., -32., .77, .36);
    impact(-6.4, -12.2, .56, .11);
    impact(-11.2, -11.6, .43, .31);
    impact(4.6, -2.4, .35, .53);
    impact(-3.5, -11.8, .91, .5);
    for (int k = 0; k < 36400; k++) {
        double x = -48 + 103 * f(), y = -75 + 148 * f();
        double r = .121 + .522 * pow(f(), 17);
        double p = f();
        if (p > min(1., .141 / r) * (.69 + .41 * n(x / 13, y / 16)))
            continue;
        impact(x, y, r, .29 + .71 * f());
    }
}
constexpr double top = 6.70, fan = .56;
bool blocked(int i, int j, double upper, double cone) {
    // Search for a vertical curtain through which the entire bounded cone must pass.
    // At each grid-column boundary every height along y is piecewise linear.
    double m = tan(rad * (bearing - cone)), M = tan(rad * (bearing + cone));
    double slope = tan(upper * rad) / cos(rad * (bearing + cone));
    double z = mesh[ix(i, j)].height;
    for (int a = i + 1; a < nx; a++) {
        double d = (a - i) * sx;
        int lo = j + floor(m * d / sy), hi = j + ceil(M * d / sy);
        if (lo < 0 || hi >= ny)
            return false;
        double h = z + d * slope + .002;
        if (mesh[ix(a, (lo + hi) / 2)].height <= h)
            continue;
        int b = lo;
        for (; b <= hi; b++)
            if (mesh[ix(a, b)].height <= h)
                break;
        if (b > hi)
            return true;
    }
    return false;
}
int main(int argc, char **argv) {
    if (argc != 4)
        return 2;
    double pitch = atof(argv[2]);
    threads = max(1, atoi(argv[3]));
    nx = 1 + ceil(106 / pitch);
    ny = 1 + ceil(150 / (1.63 * pitch));
    sx = 106. / (nx - 1);
    sy = 150. / (ny - 1);
    mesh.resize(nx * ny);
    each(surface);
    marks();
    each([](int i, int j, Cell &c) {
        if (c.deposit > .018 && i > 0 && j > 0 && i + 1 < nx && j + 1 < ny) {
            double dx = (mesh[ix(i + 1, j)].height - mesh[ix(i - 1, j)].height) / (2 * sx);
            double dy = (mesh[ix(i, j + 1)].height - mesh[ix(i, j - 1)].height) / (2 * sy);
            double slope = sqrt(dx * dx + dy * dy);
            c.mask = smooth(.5, .24, slope) * blocked(i, j, top, fan);
        }
    });
    ofstream fp(argv[1], ios::binary);
    fp.write((char *)&nx, 4);
    fp.write((char *)&ny, 4);
    vector<Node> row(nx);
    double candidate = 0, area = 0;
    for (int j = 0; j < ny; j++) {
        for (int i = 0; i < nx; i++) {
            auto &c = mesh[ix(i, j)];
            double f = c.deposit * c.mask;
            candidate += c.deposit;
            area += f;
            row[i] = {float(X(i)),
                      float(Y(j)),
                      c.height,
                      float(lerp(c.rock * 1.116, c.ice * .945, f)),
                      float(lerp(c.rock, c.ice * .994, f)),
                      float(lerp(c.rock * .942, c.ice * 1.052, f)),
                      float(f)};
        }
        fp.write((char *)row.data(), nx * sizeof(Node));
    }
    printf("%d x %d. Candidate %.1f km2, protected %.1f km2\n", nx, ny, candidate * sx * sy, area * sx * sy);
}
