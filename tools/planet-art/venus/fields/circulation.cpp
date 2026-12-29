// Cloud structure outside Akatsuki's footprint and sub-sample detail inside it.
// Coordinates in degrees east and north, with the caps in tangent planes.
#include <algorithm>
#include <atomic>
#include <cmath>
#include <cstdint>
#include <thread>
#include <vector>

namespace {
using namespace std;
constexpr double rad = 3.14159265358979323846 / 180.;
double square(double x) {
    return x * x;
}
double ramp(double x) {
    x = clamp(x, 0., 1.);
    return x * x * (3 - 2 * x);
}
double blend(double a, double b, double f) {
    return a + (b - a) * f;
}
double peak(double x, double width) {
    return exp(-square(x / width));
}
double wave(double x) {
    return sin(rad * x);
}
double delta(double dx) {
    return dx - 360. * floor(dx / 360. + .5);
}

// Different realizations of a continuous cylindrical or planar noise field.
// Angular spacing is rounded so the last cell closes exactly onto the first.
double knot(int x, int y, unsigned seed) {
    uint32_t k = uint32_t(x) * 0x7bf089b9u ^ uint32_t(y) * 0x213a456du ^ seed * 0x96de1b17u;
    k ^= k >> 16;
    k *= 0x7feb352du;
    k ^= k >> 15;
    k *= 0x846ca68bu;
    k ^= k >> 16;
    return (double(k) / 4294967296. - .5) * 4.62;
}
double noise(double lon, double lat, double dx, double dy, unsigned seed) {
    int period = int(round(360. / dx));
    double x = lon * (period / 360.), y = lat / dy;
    int i = int(floor(x)), j = int(floor(y));
    double u = ramp(x - i), v = ramp(y - j);
    i = (i % period + period) % period;
    int next = (i + 1) % period;
    return blend(blend(knot(i, j, seed), knot(next, j, seed), u),
                 blend(knot(i, j + 1, seed), knot(next, j + 1, seed), u), v);
}

// Roll a short reach of a shear interface back on itself, then feather its tails.
void eddy(double &x, double &y, double lon, double lat, double w, double h, double turn) {
    double p = delta(x - lon) / w, q = (y - lat) / h;
    double angle = turn * exp(-p * p - q * q);
    double sn = sin(angle), cs = cos(angle) - 1;
    x += w * (p * cs - q * sn);
    y += h * (q * cs + p * sn);
}

struct Parcel {
    double gray, cool, cover, lower, micro;
};
Parcel clouds(double lon, double lat) {
    // Smooth pole-centered flows. The oblique, unequal gyres interrupt the
    // southern collar while a shallower northern spiral feeds the ribbon.
    const bool north = lat > 0;
    double r = 90 - abs(lat);
    double phase = (north ? 1 : -1) * rad * lon;
    double x = r * cos(phase), y = r * sin(phase);
    if (north) {
        eddy(x, y, 2, -1, 15, 12, 1.85);
    } else {
        eddy(x, y, -3, 2, 17, 12, -2.25);
        eddy(x, y, 3, -3, 7, 6, -1.83);
    }
    x += .76 * noise(x, y, 5.4, 4.7, 41) + .19 * noise(x, y, 1.6, 1.7, 44);
    y += .67 * noise(x, y, 4.2, 4.3, 42) + .13 * noise(x, y, 1.5, 1.4, 46);
    double t = (north ? .097 : -.092) * r;
    double u = cos(t) * x + sin(t) * y, v = cos(t) * y - sin(t) * x;
    double ri = hypot(u * .94 + .6, v * 1.12 - .6);
    double polar = .042 * noise(u, v, 9, 6, 26) + .023 * noise(u, v, 6, 2, 24) +
                   .009 * noise(u, v, 2, 1, 27) - .057 * peak(ri - 18, 3.9) + .046 * peak(ri - 12, 3.1) -
                   .045 * peak(v + .5 * u, 3.4) * peak(ri, 10) + .009 * noise(x, y, 1.2, .72, 47) +
                   .005 * noise(x, y, .54, .45, 49);
    if (r < 12)
        return {polar, -.48 * polar, .026 * noise(u, v, 2.3, 1.4, 25), polar * .77, 0};

    // Broad sloping paths. In the north, a narrow lead splits from a paler
    // return across the seam. The southern arm rises into an equatorial bow.
    const double j = delta(lon - 340);
    const double west = delta(lon - 82);
    double arc = 44 - 5 * wave(lon - 313) - 3.5 * wave(3 * (lon - 300));
    double lead = lat - arc;
    double core = peak(j - .57 * (lat - 13), 18) * peak(lat - 13, 17);
    double swell = peak(west + .66 * (lat + 9), 28) * peak(lat + 9, 15);
    double active = .92 * core + .84 * swell + .16 * peak(lat, 29);
    double fine = peak(lat, 32);
    x = lon + 1.8 * wave(5 * lon + 4 * lat) + 1.8 * noise(lon, lat, 17, 13, 31);
    y = lat + 1.4 * noise(lon, lat, 23, 15, 32) + 2.7 * wave(2 * lon + 3 * lat);
    eddy(x, y, 337, 11, 12, 8, 1.11);
    eddy(x, y, 348, 18, 7, 4, -1.15);
    eddy(x, y, 352, 4, 14, 6, -1.38);
    eddy(x, y, 74, -17, 21, 9, 1.57);
    eddy(x, y, 89, -7, 12, 7, -1.72);
    eddy(x, y, 124, 8, 9, 6, 1.75);
    eddy(x, y, 7, 38, 9, 3, -1.23);
    double X = x, Y = y;
    for (double s : {6., 2.4, 1.14, .51}) {
        double dx = noise(x, y, s * 1.36, s, 33);
        double dy = noise(x, y, s * 1.58, s, 34);
        x += s * (.22 + .10 * active) * dx;
        y += s * (.059 + .18 * fine + .113 * active) * dy;
    }
    double sheet = lead + .46 * noise(lon, lat, 21, 8, 11) + .15 * noise(x, y, 5, 2, 15) +
                   .22 * noise(x, y, 19, 2, 19);
    double fork = 3.2 + 2.5 * wave(2 * (lon - 301));
    double ribbon = (1.08 + .12 * wave(3 * lon + 60) + .10 * noise(X, Y, 26, 9, 44)) *
                    (.7 * peak(sheet, 3.55) + .42 * peak(sheet - .18, 1.32) +
                     .36 * peak(sheet - fork, 1.54) - .3 * peak(sheet + 4.8, 2.33));
    ribbon *= .59 + .56 * peak(delta(lon - 320), 38) + .34 * peak(delta(lon - 92), 43);
    double below = Y + 32 + 11 * wave(X + 204) + 5 * wave(3 * X - 110);
    double spur = Y - 11 - .49 * delta(X - 339) + 6 * wave((X - 340) * 4.);
    double curl = peak(delta(X - 340), 27) * (peak(spur, 6) - .65 * peak(spur - 6.2, 4.5));
    // The short forked edge curls in toward the center. Its thin, cool return
    // passes under a warmer deck. The far end dissipates in the southern haze.
    double a0 = delta(lon - 337), b0 = lat - 13;
    eddy(a0, b0, 0, 0, 13, 9, 1.92);
    double split =
        b0 - .50 * a0 + .0045 * a0 * a0 + .48 * noise(lon, lat, 4, 3, 73) + .27 * noise(x, y, 1.9, 2.5, 74);
    double tip = peak((a0 + 2), 15), base = peak((a0 + 11), 26);
    double hook = tip * peak(split, 1.43) + .81 * base * peak(split + 1.3, 3.6) -
                  .63 * tip * peak(split - 2.1, 2.25) - .42 * base * peak(split + 5., 3.3);
    double lift = peak(below, 9) - .52 * peak(below + 8, 4.4);
    double turn = peak(delta(X - 90), 42) * peak(Y + 4 + .43 * delta(X - 90), 8);
    double front =
        .066 * wave(5 * lat - 71) - .087 * lift - .221 * ribbon - .139 * curl - .157 * turn - .105 * hook;
    // Stretch the broad decks poleward. Near the front, eddies and narrower
    // high-contrast knots gather in a single district rather than a global grain.
    double a = x + .007 * Y * Y + 6.5 * wave(3 * x - 2 * y);
    double b = y + 5 * wave(2 * x + y) - .2 * lead + .42 * sheet;
    double broad = .066 * noise(a, b, 37, 18, 1) + .028 * noise(a, b, 21, 7, 2);
    double streak = .82 * noise(a, b, 15, 2.8, 3) + .52 * noise(a, b, 8, 1.16, 4) +
                    .35 * noise(a, b, 4, .48, 5) + .17 * noise(a, b, 2, .29, 6);
    double cell = .84 * noise(x, y, 3.2, 3.96, 8) + .62 * noise(x, y, 1.3, 1.9, 9) +
                  .42 * noise(x, y, .63, .87, 10) + .27 * noise(x, y, .31, .44, 12);
    // A second, younger population of cells breaks up long, overdrawn filaments.
    double z = lon + .56 * noise(lon, lat, 5.1, 5.9, 56);
    double w = lat + .62 * noise(lon, lat, 6.7, 5.3, 57);
    z += .19 * noise(z, w, 1.83, 1.25, 60) + .054 * noise(z, w, .48, .69, 61);
    w += .16 * noise(z, w, 1.2, 1.6, 62) + .048 * noise(z, w, .53, .54, 63);
    double plumes = .72 * noise(z, w, 1.44, 2.18, 66) + .72 * noise(z, w, .81, .87, 69) +
                    .65 * noise(z, w, .47, .49, 70) + .32 * noise(z, w, .28, .26, 71) +
                    .47 * noise(lon + .07 * wave(97 * lat), lat, .35, .55, 84);
    double high = ramp(.49 + .28 * noise(z, w, 6.8, 4.6, 72) + .05 * plumes);
    double amount = .41 + .62 * high + .23 * peak(spur, 5.7);
    double filament = (.017 + .007 * fine) * streak + (.009 * fine + .021 * active) * cell +
                      (.0035 + .013 * fine + .051 * active) * plumes * amount;
    double micro = .66 * noise(x, y, .277, .34, 13) + .44 * noise(a, b, .45, .21, 14) +
                   .40 * noise(x, y, .16, .24, 16);
    double small = (.003 + .004 * fine + .009 * active) * micro;
    double veil = .014 * noise(lon, lat, 5.2, 1.7, 79) + .008 * noise(z, w, 1.1, 1.2, 86);
    small += veil * (.4 + fine + .35 * active);
    double tone = front + broad;
    double cool = .148 * ribbon + .034 * lift + .042 * curl + .026 * hook + .028 * turn - .16 * broad -
                  .09 * filament;
    double m = ramp((r - 12) / 16);
    return {blend(polar, tone + filament + small, m), blend(-.48 * polar, cool, m),
            blend(.026 * noise(u, v, 2.3, 1.4, 25), 1.05 * filament + .31 * small, m),
            blend(polar * .77, .8 * tone + .33 * filament, m), m * micro};
}
} // namespace

extern "C" void circulation(int w, int h, float *out) {
    std::atomic<int> row(0);
    auto block = [&]() {
        while (true) {
            int j = row++;
            if (j >= h)
                return;
            double lat = 90. - 180. * (j + .5) / h;
            for (int i = 0; i < w; i++) {
                Parcel p = clouds(360. * (i + .5) / w, lat);
                float *d = out + (j * w + i) * 5;
                d[0] = p.gray;
                d[1] = p.cool;
                d[2] = p.cover;
                d[3] = p.lower;
                d[4] = p.micro;
            }
        }
    };
    std::vector<std::thread> pool;
    for (int i = 0; i < 5; i++)
        pool.emplace_back(block);
    block();
    for (auto &thread : pool)
        thread.join();
}
