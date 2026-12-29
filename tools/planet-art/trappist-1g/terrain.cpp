// The Comb. Continuous surface evaluator, all distances in km except elevation (m).
#include <algorithm>
#include <array>
#include <atomic>
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <fstream>
#include <iostream>
#include <string>
#include <thread>
#include <vector>
using namespace std;
constexpr double rad = M_PI / 180, R = 7204;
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
enum Kind { OUTCROP, SPINE, SHELF, STREAM, BURIED, DEBRIS, FAN };
vector<string> kinds = {"outcrop", "spine", "shelf", "stream", "buried", "debris", "fan"};
struct Seg {
  V a, d, side;
  double l, u;
};
struct Path {
  Kind kind;
  bool closed;
  double w, strength, total = 0;
  vector<Seg> seg;
};
vector<Path> paths;
struct Group {
  int id;
  vector<int> which;
};
using Bin = vector<Group>;
constexpr int N = 62;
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
    for (int i = 0; i < n; i++) {
      double a, b;
      f >> a >> b;
      knots.push_back(xyz(a, b) * R);
    }
    vector<V> smoothPath;
    for (int i = 0; i < n; i++) {
      V b = knots[i];
      if (closed || i == n - 1) {
        smoothPath.push_back(b);
        continue;
      }
      V a = knots[max(i - 1, 0)], d = knots[min(i + 2, n - 1)], end = knots[i + 1];
      int m = clamp(int(ceil((end - b).len() / 95)), 3, 60);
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
    if (closed)
      continue;
    double margin = (k == SHELF ? w * 1.8 + 430 : k == DEBRIS ? 1120 : w * 1.8 + 130);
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
  // A length-weighted abscissa prevents a jump where two nearby shoulders
  // share the same closest distance on the inside of a bend.
  if ((path.kind == SPINE || path.kind == SHELF) && b < 2.15 * path.w) {
    double w = 0, h = 0;
    for (int i : g.which) {
      const auto &e = path.seg[i];
      V v = p - e.a;
      double t = v.dot(e.d), j = clamp(t, 0., e.l);
      V q = v - e.d * j;
      double dk = q.dot(q);
      double u1 = 1. / (dk + sq(47.));
      double wt = sq(sq(u1)) * e.l * s(1.0, .46, dk / sq(1.8 * path.w + 110.));
      w += wt;
      h += wt * (e.u + t);
    }
    if (w > 0)
      u = mix(u, h / w, s(0., 64., b));
  }
  return {b, u, side >= 0 ? b : -b};
}
// Signed distance to editable angular contours at about 2.6 km spacing.
// Separable squared Euclidean transform, horizontal pitch adjusted for latitude.
constexpr int Q = 48, W = 130 * Q, H = 95 * Q;
vector<float> dist, ice;
void fields(string alt) {
  ice.resize(2160 * 1081);
  if (!ifstream(alt, ios::binary).read((char *)ice.data(), ice.size() * 4))
    throw runtime_error("ice grid");
  vector<vector<float>> cuts(H);
  for (auto &a : paths)
    if (a.closed)
      for (auto &seg : a.seg) {
        auto xy = [](V p) { return V{(atan2(p.y, p.x) / rad + 99) * Q, (asin(p.z / R) / rad + 31) * Q, 0}; };
        V b = xy(seg.a), c = xy(seg.a + seg.d * seg.l);
        if (c.y < b.y)
          swap(b, c);
        for (int j = ceil(b.y); j < c.y; j++)
          cuts.at(j).push_back(mix(b.x, c.x, (j - b.y) / (c.y - b.y)));
      }
  dist.resize(W * H);
  vector<unsigned char> on(W * H);
  for (int j = 0; j < H; j++) {
    auto &a = cuts[j];
    sort(a.begin(), a.end());
    if (a.size() % 2)
      throw runtime_error("odd contour crossings");
    for (size_t k = 0; k < a.size(); k += 2)
      for (int i = ceil(a[k]); i < a[k + 1]; i++)
        on[j * W + i] = 1;
  }
  for (int j = 0; j < H; j++)
    for (int i = 0; i < W; i++) {
      int a = j * W + i, d = (i > 0 && on[a] != on[a - 1]) || (i < W - 1 && on[a] != on[a + 1]) ||
                             (j > 0 && on[a] != on[a - W]) || (j < H - 1 && on[a] != on[a + W]);
      dist[a] = d ? 0.f : (j ? dist[a - W] + 1 : 1.e4f);
    }
  for (int k = W * (H - 1) - 1; k >= 0; k--)
    dist[k] = min(dist[k], dist[k + W] + 1);
  vector<double> d(W), z(W + 1);
  vector<int> ids(W);
  for (int j = 0; j < H; j++) {
    double w = sq(cos((double(j) / Q - 31) * rad));
    int k = 0;
    z[0] = -1e20;
    ids[0] = 0;
    z[1] = 1e20;
    for (int i = 0; i < W; i++)
      d[i] = sq(dist[j * W + i]) / w;
    for (int i = 1; i < W; i++) {
      auto mid = [&](int t) {
        int b = ids[t];
        return .5 * (b + i + (d[i] - d[b]) / (i - b));
      };
      while (k > 0 && mid(k) <= z[k])
        k--;
      z[k + 1] = mid(k);
      k++;
      ids[k] = i;
      z[k + 1] = 1e20;
    }
    k = 0;
    for (int i = 0; i < W; i++) {
      while (z[k + 1] < i)
        k++;
      int b = ids[k];
      dist[j * W + i] = (on[j * W + i] ? 1 : -1) * (.42 + sqrt((d[b] + sq(i - b)) * w)) * R * rad / Q;
    }
  }
}
inline double interp(const vector<float> &f, double u, double v, int width) {
  int x = int(u), y = int(v), j = y * width, n = x == width - 1 ? 0 : x + 1;
  return mix(mix(f[j + x], f[j + n], u - x), mix(f[j + width + x], f[j + width + n], u - x), v - y);
}
struct Sample {
  float r, g, b, height, rough, flow, snow, rock, fan;
};
// A chain of progressively narrower tilted beds. Warp the ribs with nested faults.
// Ridged and incised populations are out of phase, so saddles receive snow.
double ridge(V v, double lambda, int oct, U seed) {
  double weight = 1, carry = 1, out = 0;
  for (int i = 0; i < oct; i++) {
    double x = abs(noise(v, lambda, seed + i * 513)), r = sq(1 - x);
    out += weight * (r - .56) * carry;
    carry = s(.02, .58, r) * .74 + .26;
    lambda *= .472;
    weight *= .665;
  }
  return out;
}
const V paper{1, 1, 1};
Sample terrain(V p) {
  double lon = atan2(p.y, p.x) / rad, lat = asin(clamp(p.z / R, -1., 1.)) / rad;
  double base = interp(ice, fmod((lon + 180) * 6, 2160.), clamp((lat + 90) * 6, 0., 1079.999999), 2160);
  double sd = -9000;
  if (lon > -98 && lon < 30 && lat > -30 && lat < 63)
    sd = interp(dist, (lon + 99) * Q, (lat + 31) * Q, W);
  double large = fb(p, 1920, 5, 907), mid = fb(p, 270, 4, 744), grain = fb(p, 24, 4, 24);
  double a = noise(p, 152, 215), b = noise(p, 83, 42), c = noise(p, 17, 61), f = noise(p, 5.5, 68);
  double band = 0, buried = 0, crag = 0, fan = 0, silt = 0, strand = 0, contour = 0, core = 0;
  double fine = fb(p, 3.1, 3, 128), roughness = .796 + .025 * large + .014 * mid + .016 * grain;
  double longwind = fb({p.x + 30 * b, p.y + 20 * a, p.z * 3 + 40 * mid + 6 * grain}, 83, 4, 110);
  double passage = 0, flute = 0;
  double foldStrength = 0, branch = 0, ribs = 0, back = 0;
  for (auto &g : bins[binid(p)]) {
    auto &path = paths[g.id];
    double w = path.w, st = path.strength;
    Hit r = closest(path, g, p);
    if (path.kind != DEBRIS && r.v > 1.8 * w + (path.kind == SHELF ? 425. : 85.))
      continue;
    double t = clamp(r.u / path.total, 0., 1.), x = r.v / w;
    if (path.kind == SPINE) {
      double q = s(1.58, .0, x);
      crag = max(crag, st * q);
    } else if (path.kind == BURIED) {
      buried = max(buried, st * s(1.62, 0, x));
    } else if (path.kind == SHELF) {
      double taper = .44 + .56 * s(0, .28, t) * s(1, .66, t);
      double fold = w * (.84 * taper * st + .18 * large + .16 * mid + .24 * a + .13 * b) - r.v;
      double cut = 118 * a + 67 * b + 29 * c + 51 * grain - 35 + 170 * (st - .84);
      double crest = min(fold + cut, fold * .54 + cut * 1.2);
      sd = max(sd, crest);
      crag = max(crag, st * s(1.4, .03, x) * taper);
    } else if (path.kind == STREAM) {
      double taper = s(0, .16, t) * s(1., .75, t);
      double u = r.signedV * (1 + .18 * sin(6 * t) + .023 * mid) + 5 * b + 1.2 * grain + .45 * f;
      core = max(core, s(57. + 12 * c, 20., r.v));
      double v = s(1.72, .31, x);
      band = max(band, v * st * (.41 + .59 * taper));
      if (v > 0 && t > 0 && t < 1) {
        V uv{u, r.u * .025, p.x * .002};
        double weave = fb(uv, 42, 5, 11) + .47 * fb({u * 1.28, r.u * .033, p.z * .0025}, 10, 3, 68);
        double line = tent(weave * 7.);
        strand += v * taper * st * (weave * 9.7 + line * 4.25);
      }
    } else if (path.kind == FAN) {
      double radius = w * (.17 + 1.32 * s(0, .86, t));
      double v = s(1.42, .34, r.v / radius);
      double t1 = s(.0, .21, t) * s(1, .54, t);
      double smoke = t1 * st * v;
      fan = max(fan, smoke);
      if (smoke > .0001) {
        double u = (r.signedV + 1.1 * grain + 5 * b + .5 * f) / (.48 + .89 * t);
        double streak = fb({u, r.u * .016, 0}, 26, 4, 12);
        strand = mix(strand, streak * 10, smoke);
      }
    } else if (path.kind == DEBRIS) {
      silt = max(silt,
                 s(0, .22, t) * s(1, .34, t) * st * s(1.75, .19, abs(r.signedV + 1.6 * f + 2.7 * grain) / w));
      // The inside current bends around the end of the hook. Both currents share
      // one transverse coordinate as they enter the fan, keeping the streaks apart.
      passage = s(0, .27, t) * s(1., .66, t) * s(1060., 360., r.v);
      double u = r.u - 640., d = r.signedV;
      double reach = .80 * u + 159.;
      double delta = reach - 2 * d;
      double valley = d + (delta - sqrt(delta * delta + sq(312.))) * .5;
      double cross = mix(d, valley, s(-105., 80., d) * s(-180., 230., u));
      cross = (cross + 3 * b + 1.63 * grain + .33 * f + .25 * fine) /
              (1. + .47 * s(250., 1870., u) * s(0, -750., d));
      flute = fb({cross, u * .016, p.z * .004}, 39, 5, 852) * 7.6 +
              fb({cross, u * .021, p.x * .003}, 9, 3, 71) * 4.9;
    }
    if ((path.kind == SPINE || path.kind == SHELF) && x < 2.2 && (sd > -420 || path.kind == SHELF)) {
      double influence = s(2.14, .16, x) * s(.0, .13, t) * s(1., .87, t);
      double along = r.u - r.v * (.46 + .14 * noise(p, 740, 63)) + 53 * a + 12 * b + 3.6 * grain + 1.5 * c;
      V loom{along, r.signedV * .405, 187. * g.id};
      double side = fb(loom, 139, 4, 45, .54);
      double foot = fb({along + 16 * side + 1.7 * f, r.signedV * .39, 145. * g.id}, 41, 3, 97, .55);
      double spurs = 1. - 2.1 * abs(side + .15 * foot);
      double high = 1. - 2. * abs(foot + .12 * grain);
      branch += influence * spurs;
      ribs += influence * high;
      back += influence * (1 - s(0, .43, abs(r.signedV + 69 * a + 38 * b + 12 * c) / w));
      foldStrength += influence;
    }
  }
  strand = mix(strand, flute, passage);
  double snowdrift = 4.1 * large + 3.5 * mid + 2.45 * grain + 1.55 * longwind + 1.35 * fine;
  double sheet = base + (1. - core) * (16. * mid + 4. * grain + 1.5 * fine + 41. * buried + 3 * longwind) +
                 .25 * strand * (1. - core);
  V color = V{218, 224, 234} + V{1.1, 1., .82} * (snowdrift + strand) - V{12, 10, 8} * band -
            V{31, 23, 17} * fan - V{49, 51, 54} * silt;
  roughness -= .084 * band + .036 * fan;
  // Mature, buried relief with a later faulted cap. Regional ice carving spares a
  // narrow continuous thalweg. Small hummocks survive on the flanks.
  double rock = 0, snow = 0, alt = sheet;
  if (sd > -310) {

    V warp{p.x + 16 * mid + 8 * b + 2 * c + .4 * f, p.y + 18 * a + 4 * grain + .35 * f,
           p.z + 7 * b + 3 * c + .36 * fine};
    V fault = {warp.y + warp.x * .74, warp.x * .27 - warp.z * .28, warp.z + .47 * warp.x + .36 * warp.y};
    double massif = ridge(fault, 148, 5, 412);
    double ridgelet = ridge({warp.y * .8 - warp.x * .6, warp.x + .9 * warp.z, warp.z * .49}, 37, 5, 717);
    double benches = ridge(p + V{f * .43 + grain * .73, c * 1.3, grain * 1.83}, 9, 5, 53);
    V fin{p.x - .31 * p.z + .72 * grain, p.y * .58 + .4 * p.z + .83 * c, p.z * .86 + f * .2 + .3 * grain};
    double rampart = ridge(fin, 18, 5, 415);
    double cleft = fb({p.x * 1.2 + .9 * c, p.y + p.z * .45, p.z * .72 + 2.2 * b}, 8, 4, 68);
    double cut = fb(warp, 72, 3, 445);
    double weight = max(.0001, foldStrength), influence = s(.03, .65, foldStrength);
    double bed = mix(.89 * massif, branch / weight, influence);
    double line = mix(.88 * ridgelet, ribs / weight, influence);
    double crown = (back / weight) * influence;
    double teeth = .4 * massif + .29 * ridgelet + .14 * benches + .85 * bed + .33 * line + .13 * rampart;
    double bath = 7 * b + 5 * grain + 4.5 * c + 2.3 * f + 1.1 * fine + 6 * a;
    double foot = sd + bath + 19 * teeth - 4 + 2.4 * cleft;
    double deep = s(-24., 142., foot);
    double high = s(-4., 204., foot);
    double incised = s(-.19, -.79, teeth + .08 * grain + .17 * cut + .09 * rampart);
    double wall = s(-2, 3, foot + 4 * ridgelet + 2.5 * rampart + 1.7 * cleft);
    double terrace = s(-27, 0, foot) * s(.37, .82, line + .48 * cut + .25 * ridgelet);
    double icebank = (1. - .58 * deep) * incised;
    double low = 1 - core;
    double raw = max(wall, terrace);
    double mantle = sat(.97 * icebank + .29 * s(.67, 1.22, teeth + .26 * grain) * s(.26, .8, mid + .4 * f));
    rock = raw * (1. - mantle) * low;

    double height = 1310 + 495 * high + 370 * crag + 275 * mid + 215 * large + 806 * teeth + 157 * cut +
                    218 * benches + 28 * fine + 411 * crown + 602 * rampart + 113 * cleft;

    double shoulder = s(-5., 45., foot);
    double rise = clamp(height, 62., 3960.);
    snow = sat(raw * low - rock);
    alt = sheet + low * (rise * (.17 * wall + .83 * shoulder) + terrace * (1 - shoulder) * 145);
    V stone = V{66, 66, 69} + V{1.13, 1., .86} * (6 * large + 5 * mid + 5 * grain + 7 * cut + 21 * teeth +
                                                  5 * benches + 4 * fine + 4 * f + 8 * rampart + 4 * cleft);
    double layer = fb(warp, 12, 4, 553);
    stone = stone + V{15, 11, 7} * s(.11, .96, layer) +
            V{19, 17, 14} * (crown * s(-.11, .59, bed + .54 * ridgelet));
    double debris = s(-26, 3, foot) * (.52 + .07 * grain + .13 * layer) * low;
    color = mix(color, V{133, 137, 143} + paper * (13 * grain + 16 * ridgelet + 10 * benches),
                debris * (1 - rock));
    color = mix(color, stone, rock);
    roughness = mix(roughness, .891 + .032 * grain + .024 * layer, rock);
  }
  return {float(color.x), float(color.y), float(color.z), float(alt), float(roughness),
          float(band),    float(snow),    float(rock),    float(fan)};
}
// Raw striped output, 9 interleaved floats per point.
int main(int argc, char **argv) {
  if (argc != 10)
    return 1;
  load(argv[1]);
  fields(argv[9]);
  int w = stoi(argv[3]), threads = stoi(argv[4]);
  double lon = stod(argv[5]), lat = stod(argv[6]), span = stod(argv[7]);
  int samples = stoi(argv[8]);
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
              double dx = samples == 1 ? .5 : (k == 0 ? .125 : k == 1 ? .375 : k == 2 ? .625 : .875);
              double dy = samples == 1 ? .5 : (k == 0 ? .625 : k == 1 ? .125 : k == 2 ? .875 : .375);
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
                value.flow += f.flow * .25;
                value.snow += f.snow * .25;
                value.rock += f.rock * .25;
                value.fan += f.fan * .25;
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
