// Saturn, Honey and pearl. Reconstruct a single representative weather epoch.
// No view, Sun, atmosphere light path, ring or time terms are inputs here.
#include <algorithm>
#include <array>
#include <atomic>
#include <cassert>
#include <cmath>
#include <cstdint>
#include <fstream>
#include <string>
#include <thread>
#include <vector>
using namespace std;
constexpr double rad = 3.14159265358979323846 / 180.;
double sat(double x) { return clamp(x, 0., 1.); }
double smooth(double a, double b, double x) {
    double u = sat((x - a) / (b - a));
    return u * u * (3 - 2 * u);
}
double bell(double d, double w) { return exp(-.5 * (d / w) * (d / w)); }
struct RGB {
    double r, g, b;
    RGB operator+(RGB c) const { return {r + c.r, g + c.g, b + c.b}; }
    RGB operator-(RGB c) const { return {r - c.r, g - c.g, b - c.b}; }
    RGB operator*(double s) const { return {r * s, g * s, b * s}; }
    RGB operator*(RGB s) const { return {r * s.r, g * s.g, b * s.b}; }
    double y() const { return .2126 * r + .7152 * g + .0722 * b; }
};
constexpr RGB white{1, 1, 1};
template <class T> T mix(T a, T b, double f) { return a + (b - a) * f; }
struct Sample {
    float a, b, c;
    RGB rgb() const { return {a, b, c}; }
};
struct Zone {
    Sample color;
    float fine;
};
template <class T> vector<T> readarray(string path, int count) {
    ifstream file(path, ios::binary);
    vector<T> a(count);
    file.read((char *)a.data(), sizeof(T) * count);
    assert(file);
    return a;
}
struct Opal {
    vector<Zone> zonal;
    vector<Sample> delta;
    Opal(string path)
        : zonal(readarray<Zone>(path + "2025-bands.f32", 900)),
          delta(readarray<Sample>(path + "2025-residual.f32", 1800 * 900)) {}
    RGB row(int i, int j, int k, double u, double &residual, double &fine) const {
        RGB raw = zonal[i].color.rgb();
        RGB d = mix(delta[1800 * i + j].rgb(), delta[1800 * i + k].rgb(), u);
        fine = zonal[i].fine;
        residual = d.y();
        return raw + white * (.94 * fine + .42 * (raw.y() - .59)) +
               mix(white * residual, d, .43) * 2.5;
    }
    RGB eval(double lon, double lat, double &residual, double &fine) const {
        double x = fmod(1799.5 + 5 * lon, 1800.), y = clamp(449.5 - 5 * lat, 0., 898.999999);
        int i = floor(y), j = floor(x), k = (j + 1) % 1800;
        double a, b, c, d;
        auto l = row(i, j, k, x - j, a, b);
        auto h = row(i + 1, j, k, x - j, c, d);
        residual = mix(a, c, y - i);
        fine = mix(b, d, y - i);
        return mix(l, h, y - i);
    }
};
// B2, exactly the linear transform up through the amber stage of the v03 study.
RGB pigment(RGB raw, double lat) {
    RGB p = raw * RGB{.961, 1.052, 1.14};
    RGB gray = white * p.y();
    double a = abs(lat);
    p = mix(p, gray * RGB{.877, 1.024, 1.156},
            sat(smooth(.22, -.035, p.r - p.b) * smooth(24, 64, a) * 1.25));
    p = mix(gray, p, 1.25);
    auto ink = [](double r, double b) -> RGB { return {r, -(.2126 * r + .0722 * b) / .7152, b}; };
    auto w = [a](double l, double i, double o, double h) {
        return smooth(l, i, a) * smooth(h, o, a);
    };
    auto delta = ink(.102, -.079) * (w(11.5, 16.6, 20, 27) * 1.18) +
                 ink(.088, -.126) * (w(18, 26, 32.5, 43) * 1.10) +
                 ink(.057, -.193) * (w(31, 42, 47, 59) * .54);
    return p + delta * (p.y() * (lat > 0 ? 1 : .88));
}
// Cartesian noise with longitude wrapped onto a cylinder, metric scaled to latitude.
double lattice(int x, int y, int z, unsigned salt) {
    unsigned h = (unsigned(x) * 0x34ac7b31u) ^ (unsigned(y) * 0xc74da87du) ^
                 (unsigned(z) * 0x2fe172cfu) ^ salt;
    h ^= h >> 16;
    h *= 0x7feb352du;
    h ^= h >> 15;
    h *= 0x846ca68bu;
    h ^= h >> 16;
    return (double(h) / 2147483648. - 1.) * 2.7;
}
double noise(double x, double y, double z, unsigned salt) {
    int i = floor(x), j = floor(y), k = floor(z);
    auto ease = [](double t) { return t * t * t * (10 + t * (-15 + 6 * t)); };
    double u = ease(x - i), v = ease(y - j), w = ease(z - k);
    auto line = [&](int iy, int iz) {
        return mix(lattice(i, iy, iz, salt), lattice(i + 1, iy, iz, salt), u);
    };
    auto plane = [&](int iz) { return mix(line(j, iz), line(j + 1, iz), v); };
    return mix(plane(k), plane(k + 1), w);
}
struct Controls {
    int stratification, threads;
    double jetContrast, vortexContrast, polarContrast, travel, phase, depth;
    void load(string path) {
        ifstream file(path + "controls.txt");
        file >> stratification >> threads >> jetContrast >> vortexContrast >> polarContrast >>
            travel >> phase >> depth;
        assert(file && stratification > 0 && stratification <= 4 && threads > 0 && threads <= 32);
    }
} controls;
struct Wind {
    float drift, shear, upper, haze;
};
struct Activity {
    float density, trigger;
};
struct Cell {
    double lon, lat, sx, sy, sign, twist, contrast;
};
struct Dynamics {
    vector<Wind> wind;
    vector<Activity> field;
    array<vector<Cell>, 181> cells;
    Dynamics(string dir)
        : wind(readarray<Wind>(dir + "wind.f32", 900)),
          field(readarray<Activity>(dir + "flow.f32", 900 * 1800)) {
        ifstream file(dir + "cells.txt");
        assert(file);
        Cell c;
        while (file >> c.lon >> c.lat >> c.sx >> c.sy >> c.sign >> c.twist >> c.contrast) {
            for (int y = 0; y <= 180; y++)
                if (abs(y - 90. - c.lat) < 4 * c.sy + 1)
                    cells[y].push_back(c);
        }
    }
    template <class T> static double between(double lat, const vector<Wind> &v, T field) {
        double u = clamp(449.5 - 5 * lat, 0., 898.999);
        int i = floor(u);
        return mix(double(v[i].*field), double(v[i + 1].*field), u - i);
    }
    double shift(double lat) const { return between(lat, wind, &Wind::drift); }
    double shear(double lat) const { return between(lat, wind, &Wind::shear); }
    double upper(double lat) const { return between(lat, wind, &Wind::upper); }
    double haze(double lat) const { return between(lat, wind, &Wind::haze); }
    Activity activity(double lon, double lat) const {
        double x = fmod(1799.5 + 5 * lon, 1800.), y = clamp(449.5 - 5 * lat, 0., 898.999999);
        int i = floor(y), j = floor(x), k = (j + 1) % 1800;
        auto row = [&](int i, auto key) {
            return mix(double(field[1800 * i + j].*key), double(field[1800 * i + k].*key), x - j);
        };
        auto get = [&](auto key) { return float(mix(row(i, key), row(i + 1, key), y - i)); };
        return {get(&Activity::density), get(&Activity::trigger)};
    }
};
// A periodic material domain in angles. Meridional and zonal scales are angular degrees.
// Local tracers suggest morphology only.
struct Point {
    double x, y, z;
    Point(double lon, double lat)
        : x(cos(lon * rad) * cos(lat * rad) / rad), y(sin(lon * rad) * cos(lat * rad) / rad),
          z(lat) {}
    double n(double u, double v, unsigned seed) const { return noise(x / u, y / u, z / v, seed); }
};
// Rounded hexagonal travel path, perturbed by minor wave modes. Shape reproduces the
// historical northern harmonic in 2019 and is extrapolated through the missing cap.
double hex(double lon) {
    double t = (6 * lon + controls.phase) * rad;
    return -controls.depth * cos(t) + .122 * cos(2 * t) - .041 * cos(3 * t) +
           .056 * cos(2 * lon * rad) - .064 * cos((3 * lon - 13) * rad);
}
struct Parcel {
    RGB color, optics;
};
Parcel field(const Opal &map, const Dynamics &air, double lon, double lat) {
    double a = abs(lat), r = 90. - a, cap = smooth(.1, 1.16, r), rho = max(.016, cos(lat * rad));
    Point origin(lon, lat);
    auto state = air.activity(lon, lat);
    double repeated = state.trigger;
    double jet = sat(.92 * state.density + .27 * air.shear(lat) + .23 * bell(lat - 14., 2.) +
                     .37 * bell(a - 62.4, 1.7) + .28 * bell(lat + 48., 1.6));
    double high = smooth(67, 80, a);
    double deck = .45 + .55 * smooth(2., 11., a);
    double convective = high * (.3 + .7 * bell(r - 7, 2.3));
    double energy = sat(.11 + .70 * jet + convective * .84 + .15 * origin.n(7.2, 2.9, 1234)) *
                    (.72 + .28 * deck);
    double t = lon, z = lat, swirl = 0., plume = 0., halo = 0., braid = 0.;
    // Local angular shear around OPAL landmarks. Adjacent tracer lobes are synthetic.
    for (const auto &cell : air.cells[int(90 + lat)]) {
        double dx = lon - cell.lon;
        if (dx < -180)
            dx += 360;
        if (dx >= 180)
            dx -= 360;
        dx *= rho / cell.sx;
        if (abs(dx) > 3.65)
            continue;
        double dy = (lat - cell.lat) / cell.sy;
        double d = dx * dx + dy * dy;
        if (d > 13.)
            continue;
        double g = exp(-.5 * d) * smooth(13, 8, d), turn = cell.twist * g, co = cos(turn),
               si = sin(turn);
        t += ((co - 1) * dx - si * dy) * cell.sx / rho;
        z += ((co - 1) * dy + si * dx) * cell.sy;
        swirl += g;
        double front = (dx * si + dy * co);
        double streak = bell(front + .34, .136) * bell(dx * co - dy * si + .55, 1.23);
        plume += cell.contrast * cell.sign * (.029 * exp(-2.75 * d) - .008 * bell(d - 1.52, .53));
        halo += cell.contrast * (.021 * streak + .005 * g * origin.n(.25, .136, 347)) *
                smooth(13, 8, d);
        // Thin paired filaments bend around the local anomaly, with a broad warm
        // flank on one side. Poleward cells keep quieter, compact appearances.
        double across = dx * co - dy * si;
        double bend = front + .54 + .14 * tanh(across) + .041 * origin.n(.54, .27, 1203);
        double fade = bell(across + .88, 1.35) * smooth(13., 7., d);
        braid += cell.contrast * (1. - .72 * high) * fade *
                 (.033 * bell(bend, .11) - .025 * bell(bend - .26, .18));
    }
    energy = sat(energy + .66 * swirl);
    // Two steps of a stream-function warp. The pair of partials gives smooth
    // rotational flow. Differential motion winds up a broad and a fine tracer.
    double bend = .32 + .54 * energy;
    double path = (lat > 0 ? hex(lon) : 0.) * bell(r - 11.5, 2.45);
    double initial = z;
    for (int i = 0; i < 2; i++) {
        double width = i ? .57 : 1.51;
        double v = i ? .44 : 1.13, x = width * .21 / rho, y = v * .21;
        unsigned seed = i ? 291 : 831;
        double dz = Point(t + x, z).n(width, v, seed) - Point(t - x, z).n(width, v, seed);
        double dx = Point(t, z + y).n(width, v, seed) - Point(t, z - y).n(width, v, seed);
        t += dx * (i ? .081 : .205) * bend * cap / rho;
        z -= dz * (i ? .075 : .178) * bend * cap;
    }
    double frontLat = initial + (z - initial) * .32;
    // Register measured features at their 2025 coordinates. Only the widths
    // of unresolved features and a few narrow belt boundaries are perturbed.
    double offset =
        (.034 * origin.n(6., 1.8, 234) + .018 * origin.n(1.4, .56, 347) + .16 * (frontLat - lat)) *
        deck * cap;
    double residual, fine;
    RGB p = pigment(map.eval(lon, lat + offset, residual, fine), lat);
    double latJet = z + path;
    double advect = air.shift(z) * (1. - high) * controls.travel;
    // Tracer rotation near the poles. Entrainment increases around the eye.
    double spin =
        high * (124. / (1. + .34 * r * r) + 18. * exp(-.07 * r) + 8. * bell(r - 11.5, 1.4));
    double back = t - 1.08 * advect - spin;
    Point octave(back, latJet);
    double shelves = octave.n(3.85, .47, 2095);
    double filaments = octave.n(2., .21, 231);
    double shallow = octave.n(.89, .117, 973);
    double grain = octave.n(.39, .084, 481);
    double tendrils = octave.n(.26, .17, 373);
    double f = .48 * shelves + .46 * filaments + .32 * shallow + .19 * grain;
    // A second, less sheared upper-cloud proxy. Its intermittent cloud heads rise
    // above longer material streaks. No directional shadow or phase law is baked.
    Point fresh(t - .31 * advect - .4 * spin, latJet + .044 * shallow * cap);
    double g = .56 * fresh.n(.55, .32, 904) + .36 * fresh.n(.26, .18, 877) +
               .21 * fresh.n(.132, .122, 521);
    double pocket = .85 * fresh.n(2.5, .97, 412) + .48 * tendrils + .82 * g;
    // Fresh cauliflowers sit above the more sheared tracers. Their area is
    // smaller than the deep sheet. Smoothly limit the rare brightest peaks.
    double small = origin.n(.27, .22, 1445), seed = origin.n(.153, .105, 6627);
    double summit = .72 * g + .24 * small + .14 * seed;
    double heads = 1.16 * tanh(pow(max(0., summit - .31), 1.62)) * sat(.57 + .66 * pocket);
    double pale = cap * (energy * (.021 * heads + .0026 * tendrils) - .0028 * energy);
    double ribbon = bell(lat - 14.42, 1.32) + .58 * bell(lat + 17.45, 1.57);
    // A secondary deck has a different transport time and is occasionally
    // exposed in narrow streamers on either side of a bright streak.
    double rolled = fresh.n(2.62, .19, 42) + .52 * fresh.n(1.14, .102, 975);
    double channel = (.58 + .42 * sat(.49 + .56 * origin.n(8., 2., 984))) * ribbon;
    double packet = (.24 * tendrils + .22 * grain + .31 * seed) * energy;
    double along = cap * (controls.jetContrast * (.0057 + .0079 * energy) * f * deck +
                          .0095 * channel * rolled + .005 * packet);
    double hot = controls.vortexContrast * (plume + halo + braid + max(0., repeated - .004) * 1.12);
    // Reconstructed eye wall radii are measured in the local tangent plane.
    double eye = 0., front = 0., cellular = 0.;
    if (a > 68.) {
        double moving = 90. - abs(mix(lat, frontLat, .6 + .26 * smooth(1., 5., r)));
        if (lat > 0) {
            double dist = 11.5 - moving + path;
            double cord = dist - .042 * filaments - .04 * origin.n(1.04, .45, 234);
            front = .017 * bell(cord + .84, .62) - .016 * bell(cord - .13, .28) -
                    .024 * smooth(-.2, .93, cord) +
                    (.008 * bell(cord + .48, .139) - .006 * bell(cord + 1.5, .21)) * (1. + .45 * f);
            cellular = bell(r - 7., 2.56) * (.043 * heads - .004 + .006 * g + .003 * small);
            eye = smooth(1.1, .69, moving);
            double wall = bell(moving - 1.17, .158);
            front += -.067 * eye + .027 * wall - .019 * bell(moving - 2.86, .91) +
                     .012 * bell(moving - 1.69, .33);
            pale += wall * (.009 * f + .015 * g);
        } else {
            double spiral = cos((2 * back + 39 * r) * rad);
            front = -.012 * smooth(9., 6., moving) + .006 * bell(moving - 7.58, .62);
            eye = smooth(2., 1.39, moving);
            front += -.052 * eye + .019 * bell(moving - 3.51, .31) +
                     .014 * bell(moving - 1.88, .18) +
                     .009 * spiral * bell(moving - 2.4, .63) * cap;
            cellular = bell(r - 5.68, 2.14) * (.024 * heads - .003 + .007 * g);
        }
        front *= controls.polarContrast;
        p = p + RGB{1.29, 1., .67} * front + RGB{1.12, 1.04, .91} * (cellular * cap);
    }
    p = p + RGB{.87, 1., .98} * along + RGB{1.02, 1.02, .97} * (pale + hot) +
        RGB{.76, -.12, -.63} * (.0029 * jet * filaments + .64 * braid);
    double q = cap * (.72 * f + .46 * g + .43 * heads + .26 * tendrils) * (.54 + .59 * energy);
    RGB optical{
        .501 + 1.92 * fine + 4.2 * residual + .05 * air.upper(lat) + .037 * q + .97 * front +
            1.6 * hot + .75 * cellular * cap,
        .501 + .018 * air.upper(lat) + .035 * air.haze(lat) - .054 * eye + .49 * fine +
            .011 * origin.n(4.3, 2.1, 432) * cap,
        .496 + .428 * tanh((.132 * q + 2.6 * repeated + 1.05 * hot + .97 * cellular * cap) / .428)};
    return {p, optical};
}
struct Word {
    uint16_t r, g, b;
};
uint16_t encode(double x) { return uint16_t(round(sat(x) * 65535.)); }
uint16_t srgb(double x) {
    x /= 1.2;
    return encode(x < .0031308 ? 12.92 * x : 1.055 * pow(x, 1. / 2.4) - .055);
}
int main(int argc, char **argv) {
    assert(argc == 3);
    int w = stoi(argv[1]), h = w / 2;
    Opal map(argv[2]);
    Dynamics air(argv[2]);
    controls.load(argv[2]);
    vector<Word> c(w * h), o(w * h);
    atomic<int> row = 0;
    auto worker = [&] {
        while (true) {
            int j = row.fetch_add(1);
            if (j >= h)
                return;
            double lat = 90. - 180. * (j + .5) / h;
            for (int i = 0; i < w; i++) {
                RGB p{}, q{};
                int n = controls.stratification;
                for (int y = 0; y < n; y++)
                    for (int x = 0; x < n; x++) {
                        double lon = 360. * (i + (x + .5) / n) / w - 180;
                        double phi = lat + (180. / h) * (.5 - (y + .5) / n);
                        auto f = field(map, air, lon, phi);
                        p = p + f.color * (1. / (n * n));
                        q = q + f.optics * (1. / (n * n));
                    }
                c[j * w + i] = {srgb(p.r), srgb(p.g), srgb(p.b)};
                o[j * w + i] = {encode(q.r), encode(q.g), encode(q.b)};
            }
        }
    };
    vector<thread> pool;
    for (int i = 0; i < controls.threads; i++)
        pool.emplace_back(worker);
    for (auto &t : pool)
        t.join();
    for (bool color : {true, false}) {
        ofstream out(string(argv[2]) + (color ? "color" : "optics") + ".raw", ios::binary);
        out.write((char *)(color ? c : o).data(), w * h * sizeof(Word));
        assert(out);
    }
}
