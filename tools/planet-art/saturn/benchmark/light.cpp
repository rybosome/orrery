// CPU sightline study only. Inputs are observation samples, never maps for the app.
// Trace the frozen B2 stations using rebuild.py. Units in the ray tracer are equatorial radii.
#include <algorithm>
#include <atomic>
#include <cassert>
#include <cmath>
#include <fstream>
#include <iostream>
#include <string>
#include <thread>
#include <vector>
using namespace std;
constexpr double R = 60268, C = 54364 / R, pi = 3.141592653589793, rad = pi / 180;
struct V {
    double x, y, z;
    V operator+(V b) const { return {x + b.x, y + b.y, z + b.z}; }
    V operator-(V b) const { return {x - b.x, y - b.y, z - b.z}; }
    V operator*(V b) const { return {x * b.x, y * b.y, z * b.z}; }
    V operator*(double f) const { return {x * f, y * f, z * f}; }
    double dot(V b) const { return x * b.x + y * b.y + z * b.z; }
    V unit() const { return *this * (1 / sqrt(dot(*this))); }
    V cross(V b) const { return {y * b.z - z * b.y, z * b.x - x * b.z, x * b.y - y * b.x}; }
    V ell() const { return {x, y, z / C}; }
};
V ray(double lon, double lat) {
    return {cos(lon * rad) * cos(lat * rad), sin(lon * rad) * cos(lat * rad), sin(lat * rad)};
}
double sat(double t) { return clamp(t, 0., 1.); }
double smooth(double a, double b, double t) {
    double f = sat((t - a) / (b - a));
    return f * f * (3 - 2 * f);
}
V mix(V a, V b, double f) { return a + (b - a) * f; }
constexpr V ones{1, 1, 1}, luma{.2126, .7152, .0722};
struct Sample {
    float a, b, c;
    V v() const { return {a, b, c}; }
};
struct Zone {
    Sample c;
    float fine;
};
template <class T> vector<T> readarray(string f, int count) {
    ifstream file("cache/" + f + ".f32", ios::binary);
    vector<T> data(count);
    file.read((char *)data.data(), sizeof(T) * count);
    assert(file);
    return data;
}
struct Epoch {
    vector<Zone> zone;
    vector<Sample> residual;
    Epoch(string tag)
        : zone(readarray<Zone>(tag + "-bands", 900)),
          residual(readarray<Sample>(tag + "-residual", 900 * 1800)) {}
    V value(double x, double y, double g) const {
        int i = floor(y), j = floor(x), k = (j + 1) % 1800;
        auto row = [&](int n) {
            V residuals = mix(residual[n * 1800 + j].v(), residual[n * 1800 + k].v(), x - j);
            V base = zone[n].c.v();
            V contrast = ones * (zone[n].fine * .94 + (base.dot(luma) - .59) * .42);
            // Keep the lightness detail at OPAL resolution. Limit false color
            // at joins from observations taken through different filters.
            return base + contrast * g +
                   mix(ones * residuals.dot(luma), residuals, .43) * (1 + 1.5 * g);
        };
        return mix(row(i), row(i + 1), y - i);
    }
};
Epoch autumn("2025");
vector<float> rel = readarray<float>("relative", 62280);
vector<double> depth(62280);
void init() {
    ifstream f("cache/occultation.txt");
    double r, t;
    vector<double> rr, tt;
    while (f >> r >> t) {
        rr.push_back(r);
        tt.push_back(t);
    }
    assert(rr.size() >= 6227);
    size_t j = 0;
    for (int i = 0; i < 62280; i++) {
        while (j + 1 < rr.size() && i + 74491. > (rr[j] + rr[j + 1]) * .5)
            j++;
        depth[i] = tt[j];
    }
}
double tau(double km) {
    if (km >= 74491 && km < 136770)
        return depth[int(km - 74491 + .5)];
    return 0;
}
double positive(double x) { return max(0., x); }
struct Station {
    int w, h, n;
    double focal, dx, dy;
    V eye, dir, up, right, sun;
    double gain, exposure, sunSize;
    double north, south, core, middle, outer, high;
    // Additive chromaticity offsets in linear RGB. Each vector has zero Y.
    // C's differences from B vary with latitude. No transfer of its geometry.
    V amber(V p, double lat) const {
        double a = abs(lat), amount = lat > 0 ? north : south;
        if (amount == 0 || a >= 69 || a <= 11.5)
            return p;
        auto ink = [](double r, double b) -> V {
            return {r, -(r * luma.x + b * luma.z) / luma.y, b};
        };
        auto window = [a](double l, double i, double o, double h) {
            return smooth(l, i, a) * smooth(h, o, a);
        };
        double ribbon = window(11.5, 16.6, 20, 27);
        double shoulder = window(18, 26, 32.5, 43);
        double temperate = window(31, 42, 47, 59);
        double collar = window(45, 56, 59, 69);
        V delta = ink(.102, -.079) * (ribbon * core) + ink(.088, -.126) * (shoulder * middle) +
                  ink(.057, -.193) * (temperate * outer) + ink(.045, -.255) * (collar * high);
        return p + delta * (amount * p.dot(luma));
    }
    V weather(V N, double mu, double s) const {
        double lat = asin(clamp(N.z, -1., 1.)) / rad;
        double y = clamp(449.5 - lat * 5, 0., 898.99999);
        double x = fmod(1799.5 + atan2(N.y, N.x) * 5 / rad, 1800.);
        V raw = autumn.value(x, y, gain);
        // Display adaptation is an artistic choice.
        V pigment = raw * V{.961, 1.052, 1.14};
        V gray = ones * pigment.dot(luma);
        // A four-filter integration leaves green poorly constrained and an implausibly
        // mauve pole. Let the measured fading red-blue difference guide a gray-blue end.
        double cool = smooth(.22, -.035, pigment.x - pigment.z) * smooth(24, 64, abs(lat));
        V hazeColor = gray * V{.877, 1.024, 1.156};
        pigment = mix(pigment, hazeColor, sat(cool * 1.25));
        pigment = mix(gray, pigment, .75 + .50 * gain);
        pigment = amber(pigment, lat);
        double path = 1 / sqrt(mu * mu + .015) + 1 / sqrt(s * s + .015);
        double haze = 1 - exp(-.066 * positive(path - 2.1));
        V source = V{.82, .96, 1.16} * gray;
        return mix(pigment, source, haze);
    }
    V sample(double x, double y, double u, double v) const {
        V d = (dir * (-focal) + right * x + up * y).unit();
        V a = d.ell(), b = eye.ell();
        double A = a.dot(a), B = a.dot(b), disc = B * B - A * (b.dot(b) - 1);
        double globe = disc > 0 ? (-B - sqrt(disc)) / A : 1e9;
        double plane = abs(d.z) > 1e-12 ? -eye.z / d.z : -1;
        V color = {};
        V ref = V{0, 0, 1}.cross(sun).unit();
        V L = (sun + (ref * u + sun.cross(ref) * v) * sunSize).unit();
        if (globe < 1e9) {
            V p = eye + d * globe, N = p.ell().ell().unit();
            double mu = positive(-N.dot(d)), s = N.dot(L), day = positive(s);
            double tt = abs(L.z) > 1e-10 ? -p.z / L.z : -1;
            double trans = 1;
            if (tt > 0 && tt < 4) {
                V pp = p + L * tt;
                trans = exp(-tau(R * sqrt(pp.x * pp.x + pp.y * pp.y)) / abs(L.z));
            }
            double facing = positive(-L.dot(d));
            // Bounded empirical limb and path law for comparing colors at fixed geometry.
            double zenith = pow(day + .006 * pow(positive(1 - abs(s) / .024), 2), .83);
            double emergent = pow(.10 + .90 * mu, .158);
            double direct = zenith * emergent * (.84 + .16 * facing);
            // Low, directional placeholders for light returned from the rings.
            double lat = abs(p.z);
            double returnLight = .024 * exp(-pow((lat - .33) / .30, 2)) * abs(L.z) *
                                 (.34 + .66 * sat(s + .65)) * (p.z * L.z > 0 ? 1 : .27);
            double irradiance = direct * (trans + .004 * (1 - trans)) + returnLight;
            color = weather(N, mu, s) * irradiance;
        }
        if (plane > 0 && plane < globe) {
            V q = eye + d * plane;
            double r = sqrt(q.dot(q)), km = r * R;
            double t = tau(km);
            if (t <= 0)
                return color;
            double m = max(.00001, abs(d.z)), s = max(.00001, abs(L.z));
            double T = exp(-t / m), T0 = exp(-t / s);
            V l = L.ell();
            double z = q.dot(l);
            double vis = (z < 0 && z * z > (q.dot(q) - 1) * l.dot(l)) ? 0 : 1;
            bool lit = eye.z * L.z > 0;
            bool bRing = km >= 91975 && km < 117570, aRing = km >= 122050;
            double c = -L.dot(d), phase = acos(clamp(c, -1., 1.));
            // Integrate a homogeneous slab from the near or far face. No division by zero at equal
            // elevation.
            double reflected = s / (m + s) * (1 - T * T0);
            double through = abs(m - s) < 1.e-6 ? t / m * T : s * (T - T0) / (m - s);
            double phaseTerm = (.265 + .39 * exp(-phase * 1.28) + .12 * exp(-phase * 30) +
                                .41 * pow((1 - c) * .5, 9));
            double brightness = bRing ? .648 : (aRing ? .431 : (km > 117570 ? .406 : .299));
            double split = rel[int(km - 74491 + .5)];
            double local = 1 + (split - 1) * (1.7 + 1.20 * gain);
            if (aRing)
                local *= .94 - .13 * gain;
            if (!aRing && !bRing)
                local *= .88 - .09 * gain;
            double multi = lit ? .15 * reflected * (1 - T0) : .030 * reflected * (1 - T0);
            double scatter = (lit ? reflected : through) + multi;
            V tint = (bRing   ? V{1.105, .99, .862}
                      : aRing ? V{1.059, .993, .93}
                              : V{1.02, .99, 1.03});
            tint = mix(ones, tint, .72 + gain * .51);
            double light = phaseTerm * scatter * brightness * local * vis;
            // Directional proxy for a partially illuminated disk as seen from each ring sample.
            double back = .018 * (1 - T) * brightness * pow(.5 + .5 * L.dot(q) / r, 1.7) / (r * r);
            color = color * T + tint * light + V{1, .84, .63} * back;
        }
        return color;
    }
    void render(const string &name) const {
        vector<unsigned char> dst(w * h * 3);
        atomic<int> next(0);
        auto worker = [&] {
            while (true) {
                int j = next++;
                if (j >= h)
                    break;
                for (int i = 0; i < w; i++) {
                    V value = {};
                    for (int k = 0; k < n; k++) {
                        double h1 = fmod((k + .5) * .61803398875, 1.), h2 = (k + .5) / n;
                        double radius = sqrt(h2), theta = k * 2 * pi * .41421356237;
                        value = value + sample(i + h1 - w * .5 + dx, h * .5 - j - h2 - dy,
                                               radius * cos(theta), radius * sin(theta));
                    }
                    auto encode = [&](double t) {
                        t = positive(t * exposure / n);
                        if (t > .94)
                            t = .94 + .06 * (1 - exp(-((t - .94) / .06)));
                        return (unsigned char)round(
                            255 * (t < .0031308 ? 12.92 * t : 1.055 * pow(t, 1 / 2.4) - .055));
                    };
                    int at = (j * w + i) * 3;
                    dst[at] = encode(value.x);
                    dst[at + 1] = encode(value.y);
                    dst[at + 2] = encode(value.z);
                }
            }
        };
        vector<thread> threads;
        for (int i = 0; i < 7; i++)
            threads.emplace_back(worker);
        for (auto &t : threads)
            t.join();
        ofstream out(name + ".ppm", ios::binary);
        out << "P6\n" << w << " " << h << "\n255\n";
        out.write((char *)dst.data(), dst.size());
        assert(out);
    }
};
int main() {
    init();
    string name;
    Station st;
    double lon, lat, D, slon, slat, roll;
    while (cin >> name >> st.w >> st.h >> st.n >> st.focal >> st.dx >> st.dy >> lon >> lat >> D >>
           slon >> slat >> roll >> st.gain >> st.exposure >> st.sunSize >> st.north >> st.south >>
           st.core >> st.middle >> st.outer >> st.high) {
        st.dir = ray(lon, lat);
        st.eye = st.dir * D;
        st.sun = ray(slon, slat);
        V e = ray(lon + 90, 0);
        st.up = st.dir.cross(e) * cos(roll * rad) + e * sin(roll * rad);
        st.right = st.up.cross(st.dir);
        cerr << name << endl;
        st.render(name);
    }
}
