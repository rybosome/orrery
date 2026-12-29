#define main build_terrain
#include "terrain.cpp"
#undef main
#include <cassert>
#include <cstring>
double measure(V a, V b) {
    auto left = terrain(a * R), right = terrain(b * R);
    array<float, 9> x, y;
    static_assert(sizeof(left) == sizeof(x));
    memcpy(x.data(), &left, sizeof(left));
    memcpy(y.data(), &right, sizeof(right));
    double d = 0;
    for (int i = 0; i < 9; i++)
        d = max(d, abs(double(x[i]) - y[i]));
    return d;
}
int main(int argc, char **argv) {
    assert(argc == 2);
    load(argv[1]);
    double seam = 0, pole = 0;
    for (int i = 0; i <= 4096; i++) {
        double t = double(i) / 4096;
        seam = max(seam, measure(xyz(-180., 180 * t - 90), xyz(180., 180 * t - 90)));
        for (int sign : {-1, 1})
            pole = max(pole, measure(xyz(t * 360, sign * 90.), xyz(0, sign * 90.)));
    }
    assert(max(pole, seam) < 0.001);
    cout << "{\"directions_per_test\":4097,\"wrap_max\":" << seam << ",\"pole_max\":" << pole << "}\n";
}
