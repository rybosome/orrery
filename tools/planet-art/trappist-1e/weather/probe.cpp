// Builds as a separate numerical check. Source fields remain untouched.
#define main weather_build_entry
#include "sky.cpp"
#undef main
#include <cassert>
#include <cstring>

int main() {
    static_assert(sizeof(Fields) == 3 * sizeof(float));
    static_assert(sizeof(Column) == 6 * sizeof(float));
    int lanes[] = {0, 0, 0};
    for (const auto &b : bands) {
        ++lanes[b.kind];
        assert(b.knots.size() >= 2);
        assert(b.knots.front().activity == 0 && b.knots.back().activity == 0);
        float last = -180;
        for (const auto &g : b.knots) {
            assert(g.lon > last && g.lon < 180 && fabs(g.lat) < 90);
            assert(g.width > 0 && g.activity >= 0);
            last = g.lon;
        }
    }
    for (const auto &m : centers) {
        assert(fabs(m.lon) < 180 && fabs(m.lat) < 90 && m.r1 > 0 && m.r2 > 0 && m.vigor > 0);
    }
    // Longitude can take either value at exactly the same direction.
    for (int i = 0; i <= 2048; ++i) {
        float p = 180.f * i / 2048 - 90.f;
        P ray = {-R * cosf(p * K), 0, R * sinf(p * K)};
        Column left = solve(ray, -180, p, column(-180));
        Column right = solve(ray, 180, p, column(180));
        assert(memcmp(&left, &right, sizeof(Column)) == 0);
    }
    // The pole is a single point however many meridians enter it.
    for (int sign : {-1, 1}) {
        P ray = {0, 0, sign * R};
        Column ref = solve(ray, 0, sign * 90, column(0));
        for (int i = 0; i <= 4096; ++i) {
            float l = 360.f * i / 4096 - 180.f;
            Column c = solve(ray, l, sign * 90, column(l));
            assert(memcmp(&ref, &c, sizeof(Column)) == 0);
            assert(c.high.tau == 0 && c.low.tau == 0);
        }
    }
    cout << "{ \"exact_seam_pairs\": 2049, \"longitudes_per_pole\": 4097, \"centers\": " << size(centers)
         << ", \"cores\": " << lanes[0] << ", \"plumes\": " << lanes[1] << ", \"streets\": " << lanes[2]
         << " }\n";
}
