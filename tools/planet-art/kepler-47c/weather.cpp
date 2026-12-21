// Equirectangular texel centres, north first. Sample every octave in
// Cartesian space so no wrap or pole needs a separate noise chart.
#include "weather.h"
#include <algorithm>
#include <atomic>
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <thread>
#include <vector>

namespace {
using namespace std;
constexpr double pi = 3.141592653589793;
double mix(double a, double b, double t) { return a + (b - a) * t; }
double sat(double x) { return clamp(x, 0., 1.); }
double ramp(double a, double b, double x) {
  double t = sat((x - a) / (b - a));
  return t * t * (3 - 2 * t);
}
double bell(double x) { return abs(x) > 4 ? 0 : exp(-x * x); }

struct V {
  double x, y, z;
  V operator+(V b) const { return {x + b.x, y + b.y, z + b.z}; }
  V operator*(double f) const { return {x * f, y * f, z * f}; }
};

// Smooth value noise. Unsigned modular arithmetic, independent of thread order.
double corner(uint32_t h) {
  h ^= h >> 16;
  h *= 0x7feb352dU;
  h ^= h >> 15;
  h *= 0x846ca68bU;
  h ^= h >> 16;
  return h / 2147483648. - 1;
}
double noise(V p) {
  constexpr uint32_t i = 0x93037f51U, j = 0xb5297a4dU, k = 0x68e31da5U;
  int x = floor(p.x), y = floor(p.y), z = floor(p.z);
  uint32_t a = i * x + j * y + k * z + seed;
  double u = ramp(0, 1, p.x - x), v = ramp(0, 1, p.y - y),
         w = ramp(0, 1, p.z - z);
  auto row = [&](uint32_t b) { return mix(corner(b), corner(b + i), u); };
  return mix(mix(row(a), row(a + j), v), mix(row(a + k), row(a + k + j), v), w);
}
double fractal(V p, int n = 6, double gain = .55) {
  double sum = 0, amp = 1;
  for (int l = 0; l < n; l++) {
    sum += noise(p) * amp;
    p = V{.8 * p.x + .6 * p.y, .8 * p.y - .6 * p.x, p.z} * 2.07 +
        V{3.1, 1.2, 13.4};
    amp *= gain;
  }
  return sum;
}
// Stretch in the zonal direction, then carry short waves around long
// ones. Thin pigment streaks and ragged edges see the same displacement.
V drift(V p, double falloff) {
  for (double scale : {3., 8., 21., 55., 143., 372.}) {
    V q = p * scale;
    double f = falloff / scale;
    double swirl = noise(q + V{73, 8, 5});
    p = p + V{noise(q) - p.y * swirl, noise(q + V{39, 17, 8}) + p.x * swirl,
              noise(q + V{11, 32, 5}) * .56} *
                f;
    falloff *= .90;
  }
  return p;
}

// The tabulated centre and width are advected together. Cosine ease
// avoids a kink where a narrow tip separates from the broad sheet.
struct Bank {
  double v, width, density;
};
template <int N> Bank section(const Station (&s)[N], double u) {
  for (int i = 1; i < N; i++) {
    const auto &a = s[i - 1], &b = s[i];
    if (u <= b.u) {
      double f = ramp(a.u, b.u, u);
      return {mix(a.v, b.v, f), mix(a.width, b.width, f),
              mix(a.density, b.density, f)};
    }
  }
  return {s[N - 1].v, 1, 0};
}

struct Fields {
  V low;
  double cover, light, crest;
};
Fields weather(V p) {
  auto [x, y, z] = p;
  V q = drift(p, .32);
  double folds = fractal({q.x * 9, q.y * 9, q.z * 33}, 6);
  double silk = fractal({q.x * 39, q.y * 39, q.z * 170}, 5);
  double billow = fractal(q * 7, 5);
  double hood = ramp(.35, .81, z + .052 * folds);
  double tint = 6 * folds + 4 * billow + 2.5 * silk;
  double passage = 0, coverage = .034 + .026 * folds + .018 * silk;
  double light = .59 + .08 * billow + .05 * silk, crest = .03;
  // On the far hemisphere, loose parallel tails spreading
  // south of a single, very diffuse, trailing condensation.
  if (x < 0) {
    double e = y + .14 * folds, a = z + .20 + .18 * y + .026 * folds;
    double fan = bell((e + .17) / .54) * ramp(0, .65, -x);
    double ribs = bell(a / .075) + .57 * bell((a + .094 + .068 * y) / .032) +
                  .36 * bell((a + .17 + .10 * y) / .058);
    double mass =
        fan * sat(ribs * (.51 + .17 * billow + .12 * silk + .08 * folds));
    coverage += mass;
    light += .17 * mass;
    crest += .47 * mass;
    passage = .48 * fan * bell((a - .09) / .093);
  }
  // The front chart is defined analytically on the sphere. It has
  // compact support inside the visible hemisphere. No raster inputs.
  if (x > .24 && z > .06) {
    double k = 575.85 * sqrt(observer * observer - 1) / (observer - x);
    double u = 615.23 + k * y, v = 627.88 - k * z;
    double area = ramp(.24, .58, x) * ramp(.06, .22, z);
    double a = u + 13 * folds + 8 * billow, b = v + 6 * folds + 5 * billow;
    for (auto [cx, cy, r, angle] : hooks) {
      double dx = a - cx, dy = b - cy;
      double d = (dx * dx + dy * dy) / (r * r);
      if (d < 8) {
        double theta = angle * exp(-d);
        a = cx + dx * cos(theta) - dy * sin(theta);
        b = cy + dy * cos(theta) + dx * sin(theta);
      }
    }
    // Wind stretches short strands lengthwise. Successive eddies
    // fold them back into the bank, with the narrowest filaments
    // sampled only by the survey.
    for (double h : {25., 10., 4., 1.6, .64}) {
      V t = {a / (1.85 * h), b / h, 73.37};
      a += h * .4 * noise(t);
      b += h * .30 * noise(t + V{47, 37, 11});
    }
    double tufts = fractal({a / 37, b / 12, 38.45}, 5);
    double ribbon = fractal({a / 28, b / 3.1, 25.2}, 5);
    double thread = fractal({a / 14, b / .66, 83.7}, 4);
    double air = bell((a - 738) / corridorLength) *
                 bell((b - 385 + .106 * (a - 738)) / corridorWidth);
    passage = area * sat(air * (1.18 + .06 * tufts + .037 * ribbon));
    tint += area * (1.8 * tufts + 1.25 * ribbon + thread);
    // A second, lightly distorted set of streamlines carries loose
    // cloud away from the heavier lip. Blend their wakes over the haze.
    double f = u + 5 * folds,
           g = v + 7 * billow + 2 * folds + 2 * tufts + 1.2 * ribbon;
    double wispy = fractal({f / 41, g / 2.5, 12.84}, 6);
    double hairs = ramp(.13, .83, wispy + .37 * thread);
    double flow = (a - 825) * .11;
    double ends = bell((a - 849) / 50) * (bell((b - 316 - flow) / 4.7) +
                                          bell((b - 343 + flow * .5) / 3.7));
    ends += bell((a - 878) / 45) * bell((b - 333 + flow * .53) / 2.9);
    ends += .51 * bell((a - 638) / 86) * bell((b - 438 + .18 * (a - 640)) / 7);
    double plume = area * ends * (.27 + .33 * hairs + .09 * ribbon);
    for (bool high : {true, false}) {
      Bank s = high ? section(north, a) : section(south, a);
      double h = (b - s.v) / (s.width + 1);
      double core = bell(h * .95);
      double fringe = bell(h * .63);
      double wisps = .16 * tufts + .146 * ribbon + .095 * thread + .04 * silk +
                     .24 * hairs + .07 * wispy - .078;
      double mass =
          area * s.density *
          sat(.95 * core + .16 * fringe + fringe * wisps * (1 - .43 * core));
      mass *= 1 - .80 * ramp(.48, 1., passage);
      plume += mass;
      crest += mass * (high ? .94 : .62) * (.87 + .16 * tufts + .045 * ribbon);
    }
    coverage += plume * (1 - .25 * passage);
    light = mix(light,
                .814 + .098 * tufts + .077 * ribbon + .071 * thread +
                    .105 * hairs + .036 * wispy,
                ramp(0, .27, plume));
  }
  double polar = ramp(.994, .99998, abs(z));
  tint *= 1 - polar;
  V base = {123 + tint - 42 * hood, 130 + tint - 50 * hood,
            217 + tint - 56 * hood};
  V ink = {55 + .56 * tint, 47 + .56 * tint, 132 + .82 * tint};
  return {base * (1 - passage) + ink * passage, sat(mix(coverage, .03, polar)),
          sat(mix(light, .56, polar)), sat(mix(crest, .025, polar))};
}
uint8_t encode(double a) { return uint8_t(round(255 * sat(a))); }
} // namespace

int main(int argc, char **argv) {
  if (argc != 2 && argc != 3)
    return 1;
  bool survey = argc == 3;
  int w = atoi(argv[1]), h = w / 2;
  if (w < 512 || w > 16384 || (w & (w - 1)))
    return 1;
  // Write interleaved sRGB and linear data rows. Memory independent of height.
  constexpr int batch = 32;
  std::vector<uint8_t> pixels(w * batch * 6);
  for (int first = 0; first < h; first += batch) {
    std::atomic<int> next(0);
    auto sample = [&]() {
      for (int r; (r = next++) < batch;) {
        double lat = pi * (.5 - (first + r + .5) / h);
        if (survey)
          lat = surveyLat * pi / 180 + lat * 32. / 360;
        for (int i = 0; i < w; i++) {
          double lon = 2 * pi * ((i + .5) / w - .5);
          if (survey)
            lon = surveyLon * pi / 180 + lon * 32 / 360;
          auto [low, cover, light, crest] =
              weather({cos(lat) * cos(lon), cos(lat) * sin(lon), sin(lat)});
          uint8_t *out = &pixels[(r * w + i) * 6];
          out[0] = encode(low.x / 255);
          out[1] = encode(low.y / 255);
          out[2] = encode(low.z / 255);
          out[3] = encode(cover);
          out[4] = encode(light);
          out[5] = encode(crest);
        }
      }
    };
    std::vector<std::thread> workers;
    for (int j = 0; j < 12; j++)
      workers.emplace_back(sample);
    for (auto &t : workers)
      t.join();
    if (fwrite(pixels.data(), 1, pixels.size(), stdout) != pixels.size())
      return 1;
  }
}
