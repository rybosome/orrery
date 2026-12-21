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
double cubic(double a, double b, double da, double db, double t) {
  return mix(a, b, t * t * (3 - 2 * t)) + t * (1 - t) * mix(da, -db, t);
}

// Sample each bank as a tapered spline. A fixed grid limits the number of
// line segments evaluated per texel. All tables are read-only during baking.
struct Segment {
  Knot start, end;
  double inv, billows;
};
constexpr int count = 48, tile = 32;
std::vector<Segment> indexGrid[count][count];
int bin(double v) { return clamp(int(v / tile), 0, count - 1); }
void setup() {
  for (auto &path : fronts) {
    auto &k = path.knots;
    for (size_t i = 1; i < k.size(); i++) {
      auto interp = [&](double t, double Knot::*key) {
        double a = k[i - 1].*key, b = k[i].*key;
        return cubic(a, b, (b - k[i > 1 ? i - 2 : 0].*key) * .5,
                     (k[min(i + 1, k.size() - 1)].*key - a) * .5, t);
      };
      Knot a = k[i - 1];
      for (int j = 1; j <= 10; j++) {
        double t = j / 10.;
        Knot b{interp(t, &Knot::x), interp(t, &Knot::y),
               mix(k[i - 1].width, k[i].width, t),
               mix(k[i - 1].mass, k[i].mass, t)};
        double r = 4 * max(a.width, b.width) + 3;
        double dx = b.x - a.x, dy = b.y - a.y;
        for (int y = bin(min(a.y, b.y) - r); y <= bin(max(a.y, b.y) + r); y++)
          for (int x = bin(min(a.x, b.x) - r); x <= bin(max(a.x, b.x) + r); x++)
            indexGrid[y][x].push_back(
                {a, b, 1. / max(.0001, dx * dx + dy * dy), path.billows});
        a = b;
      }
    }
  }
}
// Soft overlapping crowns. Only near the banks, at successively finer
// spacings, with partly eroded edges where they join the strands.
double puffs(double x, double y, double period) {
  x /= period;
  y /= period;
  double value = 0;
  for (int j = floor(y) - 1; j <= floor(y) + 1; j++)
    for (int i = floor(x) - 1; i <= floor(x) + 1; i++) {
      uint32_t h = seed + 32971u * i + 873583u * j;
      double u = x - i - .5 - .32 * corner(h),
             v = y - j - .5 - .32 * corner(h + 1);
      double radius = .61 + .16 * corner(h + 2);
      double cap = max(0., 1 - (u * u + v * v) / (radius * radius));
      value = max(value, sqrt(cap) * (.71 + .28 * corner(h + 3)));
    }
  return value;
}
struct Fields {
  double dye, cover, light, crest;
};
Fields weather(V p) {
  auto [x, y, z] = p;
  V air = drift(p, .38);
  V veil{air.x, air.y, air.z * 3.6};
  double wash = fractal(veil * 3.8), mist = fractal(veil * 17., 6, .6);
  double silk = fractal(V{air.x, air.y, air.z * 6} * 47., 5, .61);
  double dye =
      .47 + .113 * wash + .069 * mist + .021 * silk + .063 * fractal(air * 2.4);
  double cover = .012 + .094 * sat(.4 + wash * .54 + mist * .28) +
                 .046 * bell((mist + .27 * silk) * 5);
  double crest = .024 + .023 * mist;
  double light = .46 + .10 * wash + .094 * mist + .07 * silk;

  // Far side. Offset crests of a long meander bracket a turbulent pool.
  double far = ramp(.22, -.6, x);
  double track = air.z - .22 * sin(air.y * 4.4) - .045 * wash;
  double arc = far * (.72 * bell((track - .22) * 16) +
                      .47 * bell((track + .15 + .12 * air.y) * 27) +
                      .33 * bell((track - .34) * 29));
  double eddy =
      far *
      bell((hypot((air.y + .15) * .75, air.z - .33) - .26 + .015 * mist) * 24);
  double rear = sat((arc + eddy * .67) * (.83 + .26 * silk + .14 * mist));
  cover += rear * .84;
  crest += rear * .7;
  light += rear * .38;
  dye -= far * .22 * bell((track - .03) * 7.);
  // Keep the chart away from the limb and the poles.
  if (x > .20) {
    double edge = ramp(.20, .51, x);
    double k = bendScale * sqrt(observer * observer - 1) / (observer - x);
    double u = 622 + k * y, v = 624 - k * z;
    V q = p * 38. + air * 4.;
    double fine = fractal(q * 3., 6, .59), tuft = fractal(p * 265., 5, .59);
    double foam = fractal(q, 6, .55);
    double shift = fractal(p * 13., 6);
    // Smaller displacements along the outer arc keep its narrow lane open.
    double billow = ramp(610, 880, v) * ramp(1020, 762, u);
    double jitter = .64 + billow * .35;
    double X = u + jitter * (13 * shift + 3 * foam + 1.05 * fine + .32 * tuft);
    double Y =
        v + jitter * (11 * fractal(p * 16. + V{7, 11, 19}, 6) +
                      4 * fractal(q + V{1, 2, 4}, 6) + .96 * fine + .23 * silk);
    double core = 0, stream = 0, apron = 0;
    for (auto &s : indexGrid[bin(Y)][bin(X)]) {
      auto a = s.start, b = s.end;
      double dx = b.x - a.x, dy = b.y - a.y;
      double t = sat(((X - a.x) * dx + (Y - a.y) * dy) * s.inv);
      double w = mix(a.width, b.width, t) * (.60 + .13 * s.billows);
      double ex = X - a.x - t * dx, ey = Y - a.y - t * dy;
      double d2 = (ex * ex + ey * ey) / (w * w);
      if (d2 > 16)
        continue;
      double m = mix(a.mass, b.mass, t), d = sqrt(d2);
      // Follow each guide in its own tangent frame. Long wisps fan apart
      // as the path dissolves into the more isotropic cell walls.
      double along = (u + v) * .003;
      double grain = sin(d * 8 + along + 1.4 * shift + foam * .61) +
                     .53 * sin(d * 19 - 2 * along + mist);
      double ribbon = .93 + .32 * grain * (1 - s.billows);
      double r = sat(1 - d * .25);
      double fall = m * r * r;
      apron = max(apron, fall * ribbon);
      core = max(core, m * ribbon * bell(d * 1.17));
      // Hairline filaments follow equal distances to the moving spine.
      stream = max(stream,
                   fall * (.75 * bell((d - .81) * 7) +
                           .96 * bell((d - 1.49) * 10) + bell((d - 2.4) * 13)));
    }
    // Film of thin turbulent strands on both sides of a bank.
    double lace = bell((foam + .47 * shift + .27 * fine + .15 * mist) * 5);
    double hairs = stream * (1 - billow * .62) + .48 * sqrt(apron) * lace;
    double heads = 0;
    if (apron > 0) {
      double a = u + 3 * shift + .82 * foam + .11 * tuft,
             b = v + 2.2 * wash + .9 * fine + .14 * silk;
      heads = .50 * puffs(a, b, 17) + .32 * puffs(a + .4 * tuft, b, 6.7) +
              .18 * puffs(a, b, 2.44);
    }
    double puff = (foam * .12 + fine * .078 + tuft * .04 + (heads - .4) * .52) *
                  (.47 + billow);
    heads *= ramp(0, .073, apron);
    double dense =
        sat(core * .72 + .31 * hairs + .16 * apron + puff * ramp(0, .4, apron));
    double gauze = apron * (.21 + .17 * mist + .1 * silk);
    double weight = edge * sat(.78 * dense + .52 * hairs + gauze);
    double tower =
        ramp(.09, .99, dense) * (.3 + .79 * heads) * (.47 + .65 * billow);
    double flank = bell((v - 717) / 225) * ramp(920, 565, u);
    double veilAir =
        sat(.36 + .26 * mist + .21 * wash + .18 * foam + .15 * silk);
    weight += edge * (1 - weight) * (.06 + .19 * flank) * veilAir;
    double knot = sat(.16 + .87 * core + puff);
    double fold = fractal(p * 23. + air * 4., 5);
    // Let the haze curl into narrow threads even where there is no bank.
    double gust = bell((silk * .31 + mist + .47 * wash) * 3.4);
    weight *= .83 + .17 * sat(.55 + .95 * fold + heads);
    weight += edge * .13 * gust * (1 - weight);
    dye +=
        edge * (.04 * silk + .062 * foam + .24 * apron -
                .087 * ramp(320, 586, v) + .12 * lace * (apron + flank * .31));
    cover = mix(cover, 1., weight);
    crest += edge * sat(.76 * tower + .19 * apron + .011 * fine) *
             ramp(0, .22, apron);
    light = mix(light,
                .42 + .22 * knot + .085 * fine + .073 * tuft + .066 * silk +
                    .065 * fold + .21 * hairs + .45 * heads,
                ramp(0, .32, weight));
  }
  double polar = ramp(.999, .99999, abs(z));
  return {sat(mix(dye, .49, polar)), sat(mix(cover, .07, polar)),
          sat(mix(light, .54, polar)), sat(mix(crest, .03, polar))};
}
uint8_t encode(double a) { return uint8_t(round(255 * sat(a))); }
} // namespace

int main(int argc, char **argv) {
  if (argc != 2 && argc != 3)
    return 1;
  setup();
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
          out[0] = encode((41 + 99 * low) / 255);
          out[1] = encode((60 + 103 * low) / 255);
          out[2] = encode((88 + 106 * low) / 255);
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
