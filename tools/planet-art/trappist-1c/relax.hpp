#pragma once
// Dry collapse at the sampling scale. Edges with excessive height differences
// shed part of their excess to adjacent texels. Keep the original material for
// the footwall except where enough material falls to form a talus apron.
// Parallel reads and double buffering make the result traversal-independent.
void settle(vector<Node> &a, int w, int h, bool tile, float step, int threads) {
    size_t count = size_t(w) * h;
    vector<float> za(count), zb(count), crit(count);
    vector<float> area(h, 1);
    for (int i = 0; i < h; i++)
        if (!tile)
            area[i] = cosf(PI * ((i + .5f) / h - .5f));
    for (size_t k = 0; k < count; k++) {
        auto &s = a[k];
        za[k] = s.h;
        // Effective gradients over hundreds of metres to several km.
        // Fresh walls survive steeper than shock weakened old rubble.
        crit[k] =
            .159f + .111f * (s.young / 255.f) + .029f * (s.thrust / 255.f) - .023f * (s.mantle / 255.f);
    }
    for (int turn = 0; turn < 8; turn++) {
        atomic<int> cursor(0);
        vector<thread> pool;
        auto sweep = [&]() {
            for (int y = cursor++; y < h; y = cursor++) {
                size_t row = size_t(y) * w, up = size_t(max(0, y - 1)) * w,
                       down = size_t(min(h - 1, y + 1)) * w;
                float dx = step * area[y], sn = min(area[y], area[max(0, y - 1)]) / area[y];
                float ss = min(area[y], area[min(h - 1, y + 1)]) / area[y];
                for (int x = 0; x < w; x++) {
                    size_t k = row + x;
                    auto move = [&](size_t j, float d) {
                        float diff = za[j] - za[k];
                        float limit = d * .5f * (crit[k] + crit[j]);
                        return copysignf(max(abs(diff) - limit, 0.f), diff);
                    };
                    auto west = x == 0 ? (tile ? k : k + w - 1) : k - 1;
                    auto east = x == w - 1 ? (tile ? k : k + 1 - w) : k + 1;
                    float change = move(west, dx) + move(east, dx) + move(up + x, step) * sn +
                                   move(down + x, step) * ss;
                    zb[k] = za[k] + .1875f * change;
                }
            }
        };
        for (int t = 0; t < threads; t++)
            pool.emplace_back(sweep);
        for (auto &th : pool)
            th.join();
        za.swap(zb);
    }
    for (size_t k = 0; k < count; k++) {
        float apron = smooth(.025f, .39f, za[k] - a[k].h);
        a[k].talus = max(a[k].talus, mask(apron));
        float dy = .27f * apron;
        a[k].r = tone(mix(a[k].r, 182, dy));
        a[k].g = tone(mix(a[k].g, 152, dy));
        a[k].b = tone(mix(a[k].b, 128, dy));
        a[k].h = za[k];
    }
}
