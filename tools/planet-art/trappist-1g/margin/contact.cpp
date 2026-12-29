// Local coordinates in km, looking north at a 28 degree depression.
// Hand-set knots in u,v (a perspective sketch on the ice datum). v increases toward the observer.
#include <algorithm>
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <thread>
#include <vector>
using namespace std;
const double pi = 3.141592653589793;
const double pitch = 28 * pi / 180., range = 196., pixel = 32. / 1536.;
inline double sat(double f) { return clamp(f, 0., 1.); }
inline double smooth(double t) {
  t = sat(t);
  return t * t * (3 - 2 * t);
}
inline double ramp(double a, double b, double f) { return smooth((f - a) / (b - a)); }
inline double mix(double a, double b, double f) { return a + f * (b - a); }
inline double sq(double x) { return x * x; }
inline double bell(double x) { return exp(-x * x); }
inline uint32_t hash2(int x, int y) {
  uint32_t h = uint32_t(x) * 0x9e3779b9u + uint32_t(y) * 0x2c1b3c6du;
  h = (h ^ (h >> 16)) * 0x7feb352du;
  h = (h ^ (h >> 15)) * 0x846ca68bu;
  return h ^ (h >> 16);
}
inline double rand2(int x, int y) { return hash2(x, y) * (2. / 4294967296.) - 1.; }
inline double N(double x, double y) {
  int a = floor(x), b = floor(y);
  auto u = smooth(x - a), v = smooth(y - b);
  return mix(mix(rand2(a, b), rand2(a + 1, b), u), mix(rand2(a, b + 1), rand2(a + 1, b + 1), u), v);
}
// Piecewise-linear triangular noise for fissured faces.
inline double T(double x, double y) {
  int a = floor(x), b = floor(y);
  double u = x - a, v = y - b;
  if ((a + b) & 1) {
    if (u + v > 1)
      return (u + v - 1) * rand2(a + 1, b + 1) + (1 - v) * rand2(a + 1, b) + (1 - u) * rand2(a, b + 1);
    return (1 - u - v) * rand2(a, b) + u * rand2(a + 1, b) + v * rand2(a, b + 1);
  }
  if (u > v)
    return (1 - u) * rand2(a, b) + (u - v) * rand2(a + 1, b) + v * rand2(a + 1, b + 1);
  return (1 - v) * rand2(a, b) + (v - u) * rand2(a, b + 1) + u * rand2(a + 1, b + 1);
}
struct Pt {
  float x, y, z, r, g, b, s = 0, t = 0, k = 0;
};
Pt pt(double u, double v, double z, double r, double g, double b) {
  const double k = (512. - v) * pixel / sin(pitch);
  const double fac = 1. / (1. - k * cos(pitch) / range);
  return Pt{float((u - 768.) * pixel * fac), float(k * fac), float(z), float(r), float(g), float(b)};
}
struct Line {
  double u, v;
};
double eval(double u, const vector<Line> &coords) {
  int i = 0;
  while (i + 2 < coords.size() && coords[i + 1].u < u)
    ++i;
  auto a = coords[i], b = coords[i + 1];
  auto m = [&](int j) {
    auto c = coords[max(0, j - 1)], d = coords[min(j + 1, (int)coords.size() - 1)];
    return (d.v - c.v) / (d.u - c.u);
  };
  double k = (u - a.u) / (b.u - a.u);
  return mix(a.v, b.v, k * k * (3 - 2 * k)) + k * (1 - k) * (b.u - a.u) * ((1 - k) * m(i) - k * m(i + 1));
}
const vector<Line> suture = {{-600, 190}, {-50, 460}, {100, 586},  {200, 670},  {350, 743},  {485, 781},
                             {636, 786},  {826, 755}, {1060, 660}, {1380, 570}, {1800, 498}, {2500, 390}};
const vector<Line> bank = {{-600, -500}, {0, 280},   {180, 514},  {305, 667},  {420, 728}, {580, 738},
                           {712, 703},   {930, 625}, {1170, 572}, {1536, 510}, {2100, 460}};
const vector<Line> wake = {{-600, 390}, {0, 590},    {220, 721},  {455, 821},
                           {800, 888},  {1230, 930}, {1810, 975}, {2500, 1040}};
Pt ice(double u, double v) {
  const double main = eval(u, suture), rim = eval(u, bank), fan = eval(u, wake);
  double drip = N(.008 * u, .01 * v) + .8 * N(.016 * u, .035 * v) + .4 * N(.037 * u, .079 * v);
  const double d = v - main, e = main - rim, f = fan - main;
  double a = (d < 0 ? sq(d / e) : sq(d / f)), fall = exp(-a * .17) * ramp(175, 395, u);
  double coord = d / (d < 0 ? e : f) * 65;
  double run = v + .24 * u + 17 * N(u * .002, v * .003) + 4 * N(u * .006, v * .013);
  double shear = v - fan;
  double flow = 65 * d * 2 / (e + f) + 2.3 * drip;

  double inside = exp(-sq((d - 6) / 155)) * ramp(70, 366, u) * ramp(1440, 854, u);
  double flanks = exp(-sq((shear + 9) / 103)) * ramp(130, 446, u);
  double ff = sat(inside + flanks);
  double braid = d / (d < 0 ? e : f) * 155;
  double grit = (T(u / 148, d * .18) + .42 * T(u / 43, d * .2) + .32 * T(u / 26, d * .6)) * inside;
  grit += (T(u / 208, shear * .16) + .5 * T(u / 65, shear * .4)) * flanks;
  double band = (T(u / 202, braid * .1) + .5 * T(u / 80, braid * .2) + .36 * T(u / 26, braid * .5)) * inside;

  double grain = N(u * .004, flow * .15) + .65 * N(u * .013, flow * .41) + .32 * N(u * .069, flow * .85);
  double wind = N(u * .005, run * .071) + .8 * N(u * .014, run * .18) + .6 * N(u * .05, run * .4);
  const double arc = ramp(177, 408, u) * ramp(1514, 696, u);
  double stream = bell((d + 1.15 * drip) / 1.8) * .8 + .37 * bell((d + 5 + drip) * .9) +
                  .23 * bell((d - 8 - 1.6 * drip) / 2.) + .23 * bell((d - 3 * drip) / 7.5);
  double slip = v - fan + 4.1 * drip + 3.9 * wind;
  double m =
      arc * stream + (.48 * bell(slip / 1.97) + .24 * bell((slip + 8) / 1.55) + .29 * bell((slip + 4) / 9)) *
                         ramp(1572, 388, u) * ramp(127, 386, u);
  double thrust = bell((v - rim - 10 - 4 * drip) / 12) * ramp(475, 733, u) * ramp(1240, 987, u);
  double stress = T((u - v * 1.71 + 10 * drip) / 28, v / 138) + .27 * T(u / 17, v / 29);
  double crack = thrust * bell(stress * 14);
  double warp = (v - rim - 16) + .102 * (u - 915) - 5 * drip;
  double fissures = (.94 * bell((warp - 9) / 1.7) + .42 * bell((warp + 6) / 2.)) * bell((u - 899) / 99.);
  crack += fissures;
  double q = .648 + .047 * N(u / 240, v / 200) + .023 * N(u / 61, v / 58) + .025 * wind + .020 * drip +
             .027 * grain * fall - .232 * m - .14 * crack;
  double h = .000025 * (550 - v) - .000023 * (u - 500) + .010 * N(u / 230, v / 140) +
             .0037 * N(u / 79, v / 55) + .0011 * wind * (1. - ff) + .001 * fall * grain + .0023 * grit +
             .0018 * band + .0027 * m + .005 * bell((v - rim) / 14) * ramp(235, 387, u) +
             .0031 * thrust * fabs(stress) - .011 * crack +
             .017 * bell((u - 302) / 65) * bell((v - 741) / 25);
  Pt p = pt(u, v, h, q * .963, q * .988, q * 1.03);
  p.s = float(run + 1.7 * drip + .34 * wind);
  p.t = float(.68 * braid + 1.64 * drip + .26 * grain);
  p.k = float(ff);
  return p;
}
// Relief of an inclined, truncated spur. Shape parameters in u, v and kilometres above ice.
// u0,v0{crest}, u1,v1{termination}, width on each side, along fall, heights, angularity.
struct Spine {
  double a, b, c, d, w1, w2, t, h1, h2, p;
};
const Spine ribs[] = {
    {465, 598, 644, 522, 55, 89, 76, .79, 1.08, .74},
    {472, 676, 650, 593, 62, 70, 53, .65, 1.15, .62},
    {614, 649, 686, 590, 54, 71, 63, .70, 1.14, .55},
    {714, 665, 687, 602, 53, 77, 65, .25, .96, .83},
    {414, 617, 594, 494, 51, 88, 78, .52, .89, .7},
    {518, 548, 833, 384, 85, 103, 93, .80, 1.41, .73},
    {596, 502, 930, 403, 71, 141, 81, .99, 1.28, .9},
    {785, 640, 658, 525, 70, 111, 93, .25, .95, .95},
    {919, 575, 793, 459, 54, 108, 110, .45, 1.12, .85},
    {970, 515, 836, 377, 63, 128, 117, .68, 1.3, .78},
    {1036, 538, 946, 385, 101, 89, 89, .40, 1.26, .67},
    {873, 377, 1132, 319, 106, 125, 132, 1.201, 1.239, .76},
    {760, 352, 993, 225, 64, 123, 83, .44, .97, .84},
    {1033, 215, 1195, 193, 99, 136, 120, 1.13, 1.27, .77},
    {1137, 511, 1380, 212, 83, 123, 106, .26, 1.52, .81},
    {1210, 446, 1530, 170, 86, 127, 149, .59, 1.46, .74},
    {1345, 486, 1268, 378, 79, 79, 102, .41, 1.07, .84},
    {1499, 430, 1310, 320, 115, 146, 157, .75, 1.27, .89},
    {1543, 426, 1783, 366, 113, 147, 143, 1., 1.13, .77},
    {1331, 168, 1644, 21, 179, 206, 158, 1.56, 1.61, .56},
    {1135, 142, 1554, -109, 91, 157, 112, .39, 1.59, .75},
    {1294, 118, 1603, -12, 142, 190, 113, 1.04, 1.71, .9},
    {1474, 305, 1797, 27, 172, 167, 171, 1.55, 1.62, .72},
    {1600, 124, 1859, -130, 134, 200, 175, 1.36, 1.57, .85},
    // Stepped spurs facing the lower snowfield
    {428, 564, 498, 506, 63, 57, 138, .36, .744, .66},
    {568, 517, 640, 481, 33, 46, 116, .91, 1.22, .62},
    {748, 409, 885, 359, 88, 43, 121, 1.04, 1.33, .51},
    {867, 266, 1011, 233, 67, 53, 113, .638, 1.13, .75},
    {1006, 307, 1044, 266, 81, 88, 148, .86, .99, .52},
    {1172, 163, 1311, 119, 72, 78, 144, .875, 1.18, .67},
    // Exposed nubs on the lower ridge
    {245, 707, 296, 690, 17, 15, 18, .002, .318, .63},
    {282, 740, 311, 734, 12, 14, 16, .025, .23, .82},
    {339, 715, 357, 708, 10, 14, 13, .121, .176, .67},
    {131, 732, 145, 727, 9, 8, 17, .055, .175, .86},
    {182, 777, 191, 776, 7, 6, 6, .021, .056, .74},
    // Lower, distant ridge almost entirely overridden
    {609, 127, 661, 105, 10, 16, 25, .036, .35, .85},
    {678, 93, 725, 74, 14, 19, 23, .029, .33, .69},
    {723, 86, 761, 73, 12, 15, 21, .043, .163, .77},
    {765, 59, 784, 57, 8, 7, 18, .041, .098, .78},
    {806, 41, 834, 36, 5, 8, 17, .022, .089, .73},
};
double summit(const Spine &r, double u, double v) {
  const double dx = r.c - r.a, dy = 2 * (r.d - r.b), du = u - r.a, dv = 2 * (v - r.b);
  const double inv = 1. / (dx * dx + dy * dy);
  double along = (du * dx + dv * dy) * inv, z = sat(along), k = sqrt(inv);
  double s = (dv * dx - du * dy) * k * .5;
  double w = s / (s > 0 ? r.w2 : r.w1);
  double l = (along - z) / (k * r.t);
  const double ax = fabs(w), ay = fabs(l);
  const double reach = max(max(ax, ay), (.71 * ax + .76 * ay));
  return mix(r.h1, r.h2, z) * (1. - reach * (1 + r.p * (1 - reach) * .55)) -
         max(0., reach - .75) * max(.02, mix(r.h1, r.h2, z)) * .13 -
         max(0., reach - 1.) * max(0., reach - 1.);
}

// Distance to boundaries of broken, oblique joint blocks.
double joint2(double a, double b) {
  double p = 100, q = 100;
  for (int i = floor(a) - 1; i <= floor(a) + 1; i++)
    for (int j = floor(b) - 1; j <= floor(b) + 1; j++) {
      double d = sq(a - i - .5 - .49 * rand2(i, j)) + sq(b - j - .5 - .49 * rand2(-j + 771, i));
      if (d < p) {
        q = p;
        p = d;
      } else
        q = min(q, d);
    }
  return sqrt(q) - sqrt(p);
}
const vector<Line> rear = {{-800, 1450}, {291, 697},  {368, 563}, {478, 470},  {653, 395},   {878, 272},
                           {942, 220},   {1033, 192}, {1210, 31}, {1372, -91}, {1800, -240}, {2360, -600}};
const vector<Line> front = {{-800, 1450}, {300, 605},  {364, 655},  {430, 711},  {478, 737},
                            {618, 733},   {748, 685},  {892, 645},  {1013, 597}, {1110, 570},
                            {1263, 553},  {1403, 531}, {1521, 527}, {1722, 502}, {2360, 410}};
const vector<Line> crest = {{-800, 1450}, {307, 658},  {408, 546},  {589, 506},  {666, 496},
                            {862, 372},   {971, 379},  {1110, 325}, {1183, 272}, {1243, 279},
                            {1355, 171},  {1503, 206}, {1640, 166}, {2100, 140}};
const vector<Line> amp = {{-800, -1},    {305, -.21},   {370, .324},  {461, .590},   {586, 1.008},
                          {689, .904},   {862, 1.327},  {983, 1.098}, {1168, 1.201}, {1261, 1.210},
                          {1357, 1.550}, {1616, 1.530}, {2030, 1.5}};
double plinth(double x, double y) {
  if (x < 325)
    return -1.;
  double h = eval(x, amp), t = eval(x, crest);
  double width = max(23., y < t ? t - eval(x, rear) : eval(x, front) - t);
  double d = fabs(y - t) / width;
  if (d > 1.4)
    return -.6;
  return h * (1. - .59 * d - .14 * sq(d) - .27 * sq(sq(d))) * .91 - .56 * ramp(387, 325, x);
}
const vector<Line> chute = {{-50, 1400}, {200, 1280}, {365, 1170}, {444, 1115},
                            {500, 1132}, {560, 1107}, {660, 1100}, {820, 910}};
// Broken plateaus. A wedge interpolates an inclined triangular face out to each rim.
// The outer slope changes abruptly at the line of glacial truncation.
struct Anchor {
  double x, y, z;
};
template <int n> double mesa(double x, double y, Anchor summit, const Anchor (&rim)[n], double grade) {
  double a = x - summit.x, b = y - summit.y;
  if (fabs(a) > 311 || fabs(b) > 215)
    return -1.;
  for (int i = 0; i < n; ++i) {
    Anchor p = rim[i], q = rim[(i + 1) % n];
    double u = p.x - summit.x, v = p.y - summit.y, s = q.x - summit.x, t = q.y - summit.y;
    double det = u * t - v * s;
    double m = (t * a - s * b) / det, k = (u * b - v * a) / det;
    if (m < 0 || k < 0)
      continue;
    if (m + k <= 1.)
      return p.z * m + q.z * k + summit.z * (1. - m - k);
    double xdrop = a * (1. - 1. / (m + k)), ydrop = b * (1. - 1. / (m + k));
    return (m * p.z + k * q.z) / (m + k) - grade * sqrt(xdrop * xdrop + 4 * ydrop * ydrop);
  }
  return -1.;
}
const Anchor promontory[] = {{465, 557, .71},  {504, 533, .818}, {579, 516, 1.105}, {634, 538, 1.06},
                             {687, 588, 1.09}, {675, 644, .865}, {605, 712, .393},  {516, 715, .394},
                             {436, 692, .383}, {422, 651, .44},  {435, 605, .61}};
const Anchor shoulder[] = {{624, 485, .84},  {695, 458, 1.034}, {774, 412, 1.163}, {871, 370, 1.397},
                           {913, 413, 1.39}, {973, 481, .953},  {989, 534, .677},  {926, 563, .756},
                           {867, 565, .788}, {812, 550, .951},  {718, 506, .761}};
const Anchor foreland[] = {{416, 650, .511},  {470, 629, .751}, {569, 569, .985},
                           {655, 580, 1.059}, {690, 601, .957}, {652, 650, .693},
                           {564, 689, .626},  {464, 688, .364}, {435, 673, .291}};
const Anchor east[] = {{1074, 331, 1.084}, {1201, 260, 1.288}, {1320, 187, 1.454}, {1407, 220, 1.328},
                       {1360, 242, 1.204}, {1210, 320, 1.195}, {1121, 364, 1.003}};
Pt rock(double u, double v) {
  double n1 = T((u + .46 * v) / 108, (v - .21 * u) / 77), n2 = T((u - .27 * v) / 44, (v + .33 * u) / 25),
         n3 = T((u + .22 * v) / 21, (v - .51 * u) / 13);
  double n4 = T((u - .51 * v) / 8, (v + .22 * u) / 4), n5 = T((u + .75 * v) / 4, (v - .215 * u) / 2),
         n6 = T((u + v) / 2, (v - u * .13));
  double wx = 15 * T(u / 110, -v / 45) + 7 * T(u / 31, v / 22) + 3 * n3 + 1.3 * n4 + .49 * n6;
  double wy = 11 * T(u / 64, v / 49) + 4 * T(u / 31, -v / 28) + 2 * n2 + 2 * n3 + n4 * .8 + n5 * .34;
  double nub = max(ramp(466, 365, u), ramp(230, 147, v) * ramp(1100, 985, u));
  double x = u + wx * (.68 - nub * .28), y = v + wy * (.68 - nub * .27);
  double base = plinth(x, y);
  for (const auto &r : ribs)
    base = max(base, summit(r, x, y) * mix(.992, 1., nub));
  if (x > 334 && y < 770) {
    double block = mesa(x, y, {532, 614, 1.01}, promontory, .019);
    block = max(block, mesa(x, y, {561, 619, .898}, foreland, .032));
    block = max(block, mesa(x, y, {839, 478, 1.24}, shoulder, .014));
    block = max(block, mesa(x, y, {1226, 274, 1.328}, east, .016));
    double window = ramp(351, 498, x) * ramp(1195, 891, x) * ramp(292, 438, y);
    base = max(base * (1 - .26 * window), block);
    base -= ramp(.10, .6, base) * (.20 * bell((x - 802 + .98 * (y - 566)) / 56.) * bell((y - 584) / 68.) +
                                   .13 * bell((x - 692 + .4 * (y - 650)) / 33.) * bell((y - 641) / 45.));
  }
  if (base < -.28)
    return pt(u, v, -1., .09, .08, .07);
  const double mult = mix(1., .73, nub);
  double valley = fabs(x - eval(y, chute));
  double gully = ramp(319, 395, y) * ramp(586, 542, y);
  double h = base + mult * (.099 * n1 + .042 * n2 + .019 * n3 + .009 * n4 + .005 * n5 + .003 * n6);
  h -= .47 * gully * ramp(87, 5, valley);
  // A stack of tilted units, truncated by glacial erosion.
  auto sheet = [](double z, double width) { return ramp(width, 0., z) - ramp(0., -width * 3., z); };
  auto slab = [&](double x0, double y0, double angle, double width, double height, double extent) {
    double z = (u - x0) * angle + v - y0 + 3.1 * n2 + 1.75 * n3 + .51 * n4;
    double strip = (u - x0) - (v - y0) * angle * 2.;
    return sheet(z + 2., width) * height * bell(strip / extent);
  };
  double uplift = slab(568, 683, .542, 17, .30, 200) + slab(597, 612, .45, 18, .22, 174) +
                  slab(470, 639, .33, 13, .21, 136) + slab(718, 611, .394, 7, .08, 97) +
                  slab(753, 525, .688, 15, .18, 200) + slab(847, 440, .81, 16, .23, 206) +
                  slab(977, 417, .58, 22, .25, 230) + slab(1193, 305, .453, 26, .19, 245) +
                  slab(1365, 263, .9, 15, .210, 316) + slab(1462, 428, .84, 21, .220, 280);
  h += uplift * ramp(.01, .19, h) * .61;

  double plane = h - .0019 * (x - 837) - .0042 * (y - 546) + .012 * n3 + .005 * n4 + .075 * n1 + .050 * n2;
  double strata = plane * 3.53 + .24 * n1 + .10 * n2 + .02 * n5;
  auto terrace = [](double k) {
    double d = k - floor(k);
    return ramp(.42, .58, d) - d;
  };
  h += mult * (.025 * terrace(strata) + .008 * terrace(strata * 2.89 + n3 * .13) +
               .004 * terrace(strata * 7.32 + n5 * .17));
  double joint = T((x - y * .6) / 61, (y + .33 * x) / 72) + .12 * n3 + .08 * n4 + .04 * n5;
  double broken =
      joint2((u - v * .48) / 134 + h * 1.23 + n3 * .025, (v + u * .23) / 32 + h * 2.3 + n4 * .014);
  double fresh = joint2((u + v * .64) / 16 + h * .8 + n4 * .053, (v - u * .46) / 7 + h * .88 + n5 * .023);
  h -= mult * (.027 * bell(joint * 9) + .017 * bell(broken * 14) + .005 * bell(fresh * 8));
  h += mult * (.017 * broken + .005 * fresh);

  double fines = .27 * N(x / 4., y / 3.) + .23 * n3 + .17 * n1 + .34 * n4 + .08 * n2 + .11 * n5;
  double tone = .093 + .016 * n1 + .009 * n3 + .010 * n4 + .011 * n6 + .021 * N(strata * 1.2, u / 169) +
                .010 * T(h * 56, v / 56) + .045 * fines;
  tone = max(.025, tone - .023 * bell(9 * joint) - .037 * bell(broken * 11) - .018 * bell(fresh * 10));
  double scree = ramp(.45, .12, base + .20 * n2 + .10 * n3) * ramp(.85, .4, nub);
  tone = mix(tone, .098 + .08 * fines, scree);
  double firn = ramp(369, 383, y) * ramp(607, 579, y) * ramp(22, 6, valley + 7 * n3 + 2 * n4 + 7 * n2);
  double crackwell = bell(9 * joint) * ramp(.45, .89, -n1 * .33 + n2 * .76 - n4 * .29) * ramp(.3, .97, h);
  double cap = bell((v + u * .273 - 671. - 5 * n1 - 2 * n3) / 4.) * ramp(390, 560, u) * ramp(750, 578, u);
  cap += bell((v + u * .317 - 651. + 6 * n1 + 3 * n3) / 3.) * ramp(647, 835, u) * ramp(1074, 869, u);
  double snow =
      max(firn, ramp(.401, .631, -n2 * .247 + n1 * .46 - n4 * .132 + n3 * .19) * ramp(.72, 1.29, h) +
                    .68 * crackwell + .693 * cap);
  h = mix(h, .00115 * (518 - y) + .0025 * (n2 + n4) + .012 * (valley / 20.), firn);
  return pt(u, v, h, mix(tone * 1.084, .605, sat(snow)), mix(tone, .648, sat(snow)),
            mix(tone * .891, .717, sat(snow)));
}
// Proxy for early dissection followed by gravitational redistribution.
// Descending elevation gives a topological order for an eight-neighbour catchment sweep.
void erode(vector<Pt> &p, int w, int h, double pitch) {
  const int stride[] = {1, -1, w, -w, w + 1, w - 1, -w + 1, -w - 1};
  vector<int> seq;
  vector<float> mass(p.size(), float(pitch * pitch)), cut(p.size());
  for (int y = 1; y < h - 1; ++y)
    for (int x = 1; x < w - 1; ++x)
      if (p[w * y + x].z > -.05)
        seq.push_back(w * y + x);
  sort(seq.begin(), seq.end(), [&](int a, int b) { return p[a].z == p[b].z ? a < b : p[a].z > p[b].z; });
  for (auto i : seq) {
    int down = i;
    double steep = 0.;
    for (int j : stride) {
      double dz = p[i].z - p[i + j].z;
      if (dz <= 0)
        continue;
      double d = dz / sqrt(sq(p[i + j].x - p[i].x) + sq(p[i + j].y - p[i].y));
      if (d > steep) {
        steep = d;
        down = i + j;
      }
    }
    if (down == i)
      continue;
    mass[down] += mass[i];
    double k = log(1 + mass[i] * .11);
    cut[i] = min(.078, .0054 * k) * ramp(.03, .47, steep) * ramp(.3, .16, p[i].g);
  }
  for (auto i : seq) {
    double gulley = cut[i] * .44;
    for (int s : stride)
      gulley += .07 * cut[i + s];
    p[i].z -= gulley;
  }
  // Short debris aprons, steep scarps left standing above.
  for (int iteration = 0; iteration < 8; ++iteration) {
    for (auto i : seq) {
      if (p[i].z > .41 || p[i].g > .21)
        continue;
      double top = p[i].z;
      for (int j : stride) {
        double z = p[i + j].z - .57 * sqrt(sq(p[i + j].x - p[i].x) + sq(p[i + j].y - p[i].y));
        top = max(z, top);
      }
      double add = max(0., top - p[i].z) * ramp(.39, .038, p[i].z) * .69;
      double debris = ramp(.001, .01, add);
      double ochre = .128 + .043 * rand2(i % w, i / w);
      p[i].z += add;
      p[i].r = mix(p[i].r, ochre * 1.12, debris);
      p[i].g = mix(p[i].g, ochre, debris);
      p[i].b = mix(p[i].b, ochre * .89, debris);
    }
  }
}
void grid(FILE *out, double u0, double v0, double u1, double v1, double du, double dv,
          Pt (*func)(double, double), int jobs) {
  int w = 1 + ceil((u1 - u0) / du), h = 1 + ceil((v1 - v0) / dv);
  vector<Pt> values(w * h);
  vector<thread> team;
  for (int j = 0; j < jobs; ++j)
    team.emplace_back([&, j] {
      for (int y = j; y < h; y += jobs)
        for (int x = 0; x < w; ++x) {
          double u = u0 + (x + rand2(x, 137 + y) * .195) * du, v = v0 + (y + rand2(y, -249 + x) * .195) * dv;
          values[x + y * w] = func(u, v);
        }
    });
  for (auto &t : team)
    t.join();
  if (func == rock)
    erode(values, w, h, du);
  vector<int> used(w * h, -1), quads;
  vector<Pt> pts;
  for (int y = 0; y < h - 1; ++y)
    for (int x = 0; x < w - 1; ++x) {
      int k = y * w + x;
      int corners[] = {k, k + w, k + w + 1, k + 1};
      if (func == rock && max({values[k].z, values[k + 1].z, values[k + w].z, values[k + w + 1].z}) < -.10)
        continue;
      for (auto i : corners) {
        if (used[i] < 0) {
          used[i] = pts.size();
          pts.push_back(values[i]);
        }
        quads.push_back(used[i]);
      }
    }
  uint32_t count[] = {uint32_t(pts.size()), uint32_t(quads.size() / 4)};
  fwrite(count, sizeof(uint32_t), 2, out);
  fwrite(pts.data(), sizeof(Pt), pts.size(), out);
  fwrite(quads.data(), sizeof(int), quads.size(), out);
  printf("%u vertices, %u quads\n", count[0], count[1]);
}
int main(int argc, char **argv) {
  if (argc != 4)
    return 1;
  auto file = fopen(argv[1], "wb");
  if (!file)
    return 2;
  double pitch = atof(argv[2]);
  int jobs = atoi(argv[3]);
  grid(file, -155, -185, 1780, 1300, pitch * 2.24, pitch * 1.02, ice, jobs);
  grid(file, -24, -245, 1780, 822, pitch, pitch * .48, rock, jobs);
  return fclose(file);
}
