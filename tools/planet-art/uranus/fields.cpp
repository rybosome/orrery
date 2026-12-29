// C22b, 10 November 2022. East-positive longitude and planetographic latitude in degrees.
#include <algorithm>
#include <atomic>
#include <cmath>
#include <cstdio>
#include <thread>
#include <vector>

namespace {
constexpr float pi = 3.14159265358979323846f;
constexpr int width = 4096, height = width / 2;

struct Site {
    float east, north, along, across, shear, seed, contrast;
};

struct Field {
    float displacement, texture, plumes, hood;
};
static_assert(sizeof(Field) == 16);

struct Weather {
    // Approximate centers of visible counterparts in OPAL B. Shapes are illustrative.
    Site high = {164, 41.5f, 2.26f, 1.12f, -.23f, 1.4f, .65f};
    Site low = {188, 34, 2.65f, 1.17f, .12f, 8, 1};
    float bend = 1, streaks = 1, breakup = 1;
    float edge = .036f, center = 45, halfWidth = 12.5f;
};

float fract(float x) { return x - std::floor(x); }

float hash(float u, float v) {
    float x = fract(u * .1031f), y = fract(v * .1030f), z = fract(u * .0973f);
    float d = x * (y + 33.33f) + y * (z + 33.33f) + z * (x + 33.33f);
    x += d;
    y += d;
    z += d;
    return 2 * fract((x + y) * z) - 1;
}

float ease(float x) { return x * x * (3 - 2 * x); }

float step(float start, float end, float x) {
    return ease(std::clamp((x - start) / (end - start), 0.f, 1.f));
}

float mix(float a, float b, float x) { return a + x * (b - a); }

float noise(float x, float y) {
    float u = std::floor(x), v = std::floor(y), s = ease(x - u), t = ease(y - v);
    return mix(mix(hash(u, v), hash(u + 1, v), s),
               mix(hash(u, v + 1), hash(u + 1, v + 1), s), t);
}

float fold(float x, float y) {
    return .55f * noise(x, y)
         + .29f * noise(2.21f * x + 8.4f, 2.21f * y + 8.4f)
         + .145f * noise(4.69f * x + 17.7f, 4.69f * y + 17.7f)
         + .083f * noise(9.87f * x, 9.87f * y);
}

float bell(float x, float s) {
    float u = x / s;
    return std::exp(-.5f * u * u);
}

float plume(float east, float north, const Site& site) {
    float x = std::remainder(east - site.east, 360.f) / site.along;
    float y = (north - site.north) / site.across;
    if (std::abs(x) > 20 || std::abs(y) > 15) return 0;

    float h = fold(x * 2.2f + site.seed, y * 3.7f + site.seed);
    y += x * site.shear + .12f * std::sin(x * 2.8f + site.seed) + .32f * h;
    x += .21f * h + .23f * std::sin(3 * y);
    float core = std::exp(-.65f * (x * x + y * y));
    float u = (x - 1) * 1.7f, v = (y - .32f) * 2.8f;
    float whorl = .65f * std::exp(-u * u - v * v);
    float tail = .31f * bell(x + 1.2f, 1.8f) * bell(y - .32f * std::sin(x), .3f);
    return site.contrast * std::max(0.f, (core + whorl + tail) * (.92f + .7f * h));
}

Field evaluate(float lon, float lat, const Weather& k) {
    // Equatorial projection wraps at 180° E and brings all azimuths together at each pole.
    float a = lon * pi / 180;
    float pole = std::abs(lat) == 90 ? 0 : std::cos(lat * pi / 180);
    float x = std::cos(a) * pole, y = std::sin(a) * pole;
    float wave = (.38f * std::sin(3 * a + lat * .22f) + .25f * std::cos(7 * a - 1 + lat * .05f)
                  + .15f * std::sin(13 * a + 2)) * pole;
    float base = fold(y * 6, lat * .36f + x * .2f);
    float w = fold((14 * x + 7 * y) + .9f * base,
                   (lat * .94f + .38f * wave) + (.42f * base + .2f * std::sin(2.3f * lat)));
    float w2 = fold(y * 39 - x * 19 + base * 1.5f, lat * 3.7f + w * 1.1f + wave);
    float offset = k.bend * (wave * .76f + pole * (base * .48f + w * .19f));
    float v = lat + offset;
    float hood = .28f * step(5, 44, v) + .56f * step(32.5f, 57.5f, v) + .16f * step(43, 68, v);
    float fine = pole * (.44f * base + .41f * w + .3f * w2);
    float filaments = fold(6 * x + 35 * y + w, lat * 6 + base + w + wave);
    float texture = k.streaks * (.006f * base + .014f * fine)
                  + k.breakup * .016f * bell(v - 45, 8) * (w + .9f * w2 + .55f * filaments)
                  + .006f * bell(v - 24, 2.8f) - .005f * bell(v - 12, 6);

    // Compact, signed shoulder across the approved warped haze contour.
    float t = std::clamp((v - k.center) / k.halfWidth, -1.f, 1.f);
    float g = 1 - t * t;
    texture += k.edge * 4.20136f * t * g * g * g;
    return {offset, texture, plume(lon, lat, k.high) + plume(lon, lat, k.low), hood};
}
} // namespace

int main(int argc, char** argv) {
    if (argc != 2) return 1;
    const Weather state;
    std::vector<Field> map(width * height);
    std::atomic<int> row(0);
    auto process = [&] {
        for (int j; (j = row++) < height;) {
            float lat = 90.f - 180.f * (j + .5f) / height;
            if (j == 0 || j == height - 1) lat = j == 0 ? 90.f : -90.f;
            for (int i = 0; i < width; i++) {
                float lon = 360.f * (i + .5f) / width - 180.f;
                map[j * width + i] = evaluate(lon, lat, state);
            }
        }
    };
    std::vector<std::thread> pool;
    for (int i = 0; i < 6; i++) pool.emplace_back(process);
    for (auto& thread : pool) thread.join();

    FILE* f = std::fopen(argv[1], "wbx");
    if (!f) {
        std::perror(argv[1]);
        return 2;
    }
    bool written = std::fwrite(map.data(), sizeof(Field), map.size(), f) == map.size();
    if (std::fclose(f) || !written) {
        std::perror(argv[1]);
        return 2;
    }
    return 0;
}
