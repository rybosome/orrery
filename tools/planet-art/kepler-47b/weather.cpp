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
  double u = ramp(0, 1, p.x - x), v = ramp(0, 1, p.y - y), w = ramp(0, 1, p.z - z);
  auto row = [&](uint32_t b) { return mix(corner(b), corner(b + i), u); };
  return mix(mix(row(a), row(a + j), v), mix(row(a + k), row(a + k + j), v), w);
}
double fractal(V p, int n = 6, double gain = .55) {
  double sum = 0, amp = 1;
  for (int l = 0; l < n; l++) {
    sum += noise(p) * amp;
    p = V{.8 * p.x + .6 * p.y, .8 * p.y - .6 * p.x, p.z} * 2.07 + V{3.1, 1.2, 13.4};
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
double cubic(double a, double b, double da, double db, double t) {
  return mix(a, b, t * t * (3 - 2 * t)) + t * (1 - t) * mix(da, -db, t);
}
template <size_t N> double line(const double (&knots)[N][2], double x) {
  size_t i = 0;
  while (i + 2 < N && knots[i + 1][0] < x)
    ++i;
  auto tangent = [&](size_t n) {
    auto &a = knots[n ? n - 1 : 0], &b = knots[min(n + 1, N - 1)];
    return (b[1] - a[1]) / (b[0] - a[0]);
  };
  double dx = knots[i + 1][0] - knots[i][0];
  return cubic(knots[i][1], knots[i + 1][1], dx * tangent(i), dx * tangent(i + 1),
               sat((x - knots[i][0]) / dx));
}

// Southern filaments. A broad translucent apron splits into several
// stretched ropes as material rises over the lower rows.
double strands(double x, double y, double ripple, double fleck) {
  double clear = 1;
  for (auto s : comb) {
    double dx = s.x1 - s.x0, t = (x - s.x0) / dx;
    if (t <= 0 || t >= 1)
      continue;
    double axis = cubic(s.y0, s.y1, s.m0 * dx, s.m1 * dx, t);
    double w = s.width * (1.22 - .98 * t);
    double d = (y - axis + ripple * mix(1.8, .32, t)) / w;
    if (abs(d) > 10)
      continue;
    double plume =
        .22 * bell(d / 3.6) + .64 * bell(d * 1.45) + .22 * bell((d + .9 + 1.7 * sin(t * 9)) / .45);
    for (int i = 1; i < 7; i++) {
      double bend = sin(pi * t * (1 + .19 * i) + s.x0 + .1 * fleck) * i;
      plume += .27 * bell((d - bend) / .22);
    }
    double alpha = s.density * ramp(0, .22, t) * ramp(1, .81, t) * plume * (1 + .44 * fleck);
    clear *= 1 - sat(alpha);
  }
  return 1 - clear;
}

struct Fields {
  double lower, cover, light, warm;
};
Fields weather(V p) {
  auto [x, y, z] = p;
  V air = drift(p, .45);
  V silk{air.x, air.y, air.z * 3.6};
  double plume = fractal(silk * 4.1, 7);
  double fibre = fractal(silk * 22., 6, .60);
  double wash = fractal(air * 2.6, 5);
  double warm = .45 - .24 * z + .175 * wash + .045 * plume;
  double light = .838 + .098 * plume + .065 * fibre + .05 * wash;
  light += .12 * bell((plume - .35) * 6 + fibre);
  double lace = fractal(V{air.x, air.y, air.z * 6.} * 58., 5, .62);
  light += .03 * lace + .061 * bell((fibre + .32 * lace) * 5);
  warm -= .08 * fibre;
  double cover = .989 + .014 * fibre + .018 * plume;

  // On the reverse hemisphere two pale fronts curl around a pool of ochre.
  // Leave the northern and polar hoods quieter than the equatorial weather.
  double lee = ramp(.08, -.85, x);
  double eddy = air.z + .19 * air.y - .19 * cos(4 * air.y) + .02 * plume;
  double core = lee * bell((eddy + .14) * 5);
  warm += .55 * core;
  light += lee * (.18 * bell((eddy - .09) * 26) + .12 * bell((eddy + .31) * 38)) - .22 * core;
  cover -= core * sat(.21 + .14 * fibre + .12 * plume);

  // A quieter lower deck travels southeast across the bright comb.
  V water = drift(p, .10);
  V rows{water.x, water.y, (water.z + .29 * water.y) * 2.2};
  double curl = fractal(rows * 14., 6);
  double wave = (z + .29 * y + .016 * fractal(p * 9.) + .005 * curl) / rowSpacing;
  double heads = fractal(water * 103., 5);
  double street = .5 + .5 * cos(2 * pi * wave);
  double lower = .277 + .165 * curl + .19 * street + .13 * heads + .12 * fractal(rows * 5.);
  lower += .052 * fractal(rows * 247., 5);
  lower += .14 * bell((street - .89) * 7 + heads * 2) * sat(.6 + curl);

  // Perspective guide plane, feathered on the near hemisphere.
  if (x > .23) {
    double k = 591.724 * sqrt(4.3 * 4.3 - 1) / (4.3 - x);
    double u = 612 + k * y, v = 626 - k * z;
    if (u > 200 && u < 1180 && v > 270 && v < 870) {
      V a = p * 34. + air * 8.;
      double roll = fractal(a, 6), foam = fractal(a * 3., 6);
      double ripple = fractal(V{u / 54, (v + .55 * u) / 19, 8.1}, 6, .56);
      double lint = fractal(V{u / 11, (v + .58 * u) / 4, 17.}, 5);
      // An irregular chain of overlapping billows. Use rounded distances
      // instead of displacing an already steep silhouette.
      double n = v - line(north, u + 4 * roll);
      for (int i = 0; i < 26; i++) {
        double cx = 378 + 26 * i + 10 * sin(i * 2.21), radius = 23 + 10 * cos(i * 1.77);
        if (abs(u - cx) > radius * 2)
          continue;
        double cy = line(north, cx) - radius * .66 + 10 * sin(i * 1.87);
        double dist = hypot((u - cx) * .92, v - cy) - radius;
        n = mix(n, min(n, dist),
                .78 * ramp(cy - radius, cy, v) * ramp(2 * radius, radius, abs(u - cx)));
      }
      n += northRoll * (roll + .46 * foam) + 2 * fibre;
      double s = line(south, u) - v + southShear * ripple + 3 * fibre;
      double edge = ramp(.23, .46, x) * ramp(215, 330, u) * ramp(1142, 1090, u) *
                    ramp(282, 350, v) * ramp(861, 803, v);
      double open = edge * ramp(-16, 39, n) * ramp(-26, 58, s);
      double crest = edge * bell((n + 9) / 37) * ramp(-5, 55, s);
      double foot = edge * bell((s + 16) / 53) * ramp(0, 32, n);
      double threads =
          strands(u, v, 3 * ripple + 1.1 * lint + .45 * lace, lint + .64 * foam + .45 * lace);
      cover = mix(cover, .008 + .025 * sat(fibre + .2), open * (1 - threads));
      warm += .06 * crest + .32 * foot + .07 * threads;
      light += crest * (.07 + .21 * foam + .15 * bell((n + 6) / 7)) + .085 * foot + .08 * threads +
               .16 * lint * threads;
      lower -= .06 * edge * ramp(-40, 45, s) * bell((n - 12) / 62);
    }
  }
  return {sat(lower), sat(cover), sat(light), sat(warm)};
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
          lat *= 32. / 360;
        for (int i = 0; i < w; i++) {
          double lon = 2 * pi * ((i + .5) / w - .5);
          if (survey)
            lon = 10 * pi / 180 + lon * 32 / 360;
          auto [low, cover, light, warm] =
              weather({cos(lat) * cos(lon), cos(lat) * sin(lon), sin(lat)});
          uint8_t *out = &pixels[(r * w + i) * 6];
          out[0] = encode((17 + 71 * low) / 255);
          out[1] = encode((58 + 77 * low) / 255);
          out[2] = encode((66 + 74 * low) / 255);
          out[3] = encode(cover);
          out[4] = encode(light);
          out[5] = encode(warm);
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
