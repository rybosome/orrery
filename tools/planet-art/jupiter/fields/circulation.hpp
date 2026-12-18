// Passive-cloud illustration in the wake survey coordinates.
// The stream function is a design constraint, not a retrieved wind field.
namespace tracer {
struct Eddy {
    P center, r;
    float rate, theta;
    P cs;
};
struct Paint {
    P velocity, prior, initial;
};
struct Sample {
    P light;
};
vector<Eddy> eddies, previous, tufts;
int n, m, steps;
float plumeGain, gain, scale, west, north;
vector<Sample> field;

void read(std::istream &controls) {
    u32 unique;
    controls >> scale >> n >> m >> west >> north >> steps >> gain >> plumeGain >> unique;
    for (auto dst : {&eddies, &tufts}) {
        int count = 0;
        controls >> count;
        dst->resize(count);
        for (auto &b : *dst) {
            controls >> b.center.x >> b.center.y >> b.r.x >> b.r.y >> b.rate >> b.theta;
            b.cs = {cosf(rad * b.theta), -sinf(rad * b.theta)};
        }
    }
    previous = eddies;
    for (int i = 0; i < int(previous.size()); i++) {
        auto &b = previous[i];
        P drift = knot(i, 9, unique);
        b.center = b.center + P{drift.x * b.r.x, drift.y * b.r.y} * .3f;
        b.rate *= 1.f + .21f * drift.y;
        b.cs = b.cs.rot(.32f * drift.x);
    }
}
template <class Fn> void parallel(int workers, Fn worker) {
    vector<std::thread> tt;
    std::atomic<int> next{0};
    for (int i = 0; i < workers; i++)
        tt.emplace_back([&] {
            for (int y; (y = next++) < m;) {
                for (int x = 0; x < n; x++)
                    worker(x, y);
            }
        });
    for (auto &t : tt)
        t.join();
}
template <class T, class Get> P interp(const vector<T> &a, P p, Get get) {
    float u = (p.x - west) * scale - .5f, v = (north - p.y) * scale - .5f;
    if (u < 0 || u >= n - 1 || v < 0 || v >= m - 1)
        return {0, 0};
    int x = int(u), y = int(v);
    const T *d = &a[x + n * y];
    return mix(mix(get(d[0]), get(d[1]), u - x), mix(get(d[n]), get(d[n + 1]), u - x), v - y);
}
inline P lookup(P p) {
    return interp(field, p, [](const Sample &b) { return b.light; });
}
P position(int x, int y) { return {west + (x + .5f) / scale, north - (y + .5f) / scale}; }
float component(P p, const Eddy &b) {
    P d = p - b.center;
    if (d.sq() > 6.25f * std::max(sq(b.r.x), sq(b.r.y)))
        return 0;
    d = d.rot(b.cs);
    float r = sq(d.x / b.r.x) + sq(d.y / b.r.y);
    return r > 5 ? 0 : expf(-r * 1.46f) * (1 - ramp(3, 5, r));
}
float stream(P p, bool earlier) {
    // Longest turnover is on the distorted wall. Keep the central
    // circulation weaker than its irregular satellites and return eddies.
    float x = (p.x - 73.21f) / 7.83f, y = (p.y + 22.46f) / 5.55f;
    float r = sq(x + .027f * y * y - .034f * y) + sq(y + .041f * x + .057f * x * x);
    float value = 10.f / (1.f + expf(-5.5f * (r - .88f)));
    value += .85f * bell((p.y + 16.5f) / 2.86f) * bell((p.x - 52) / 16);
    for (auto &b : (earlier ? previous : eddies))
        value -= .345f * b.rate * b.r.x * b.r.y * component(p, b);
    // Bounded stream-function ripples, strongest near the shear layers.
    const u32 k = earlier ? 190 : 0;
    float ripple = ink<346>(p, 432 + k).x * .067f + ink<895>(p, 475 + k).y * .012f +
                   ink<1852>(p, 401 + k).x * .00336f + ink<3803>(p, 485 + k).y * .00103f;
    float activity = .81f - .28f * bell((r - .89f) / .49f);
    return value + ripple * activity;
}
P paint(P p) {
    float plume = 0.f;
    for (auto &b : tufts)
        plume += b.rate * component(p, b);
    const P spread = ink<751>(p, 711);
    const P finer = ink<1997>(p, 712);
    P q = p + spread * .092f + finer * .036f + ink<4687>(p, 713) * .018f;
    P carrier = ink<377>(q, 741) * .68f + ink<877>(q, 742) * .59f + ink<1889>(q, 743) * .48f +
                ink<3545>(q, 744) * .41f + ink<7814>(q, 745) * .26f;
    float clumps = ramp(.28f, .78f, carrier.y + .44f * plume) - .23f;
    float fold = carrier.x + .56f * clumps + plume * plumeGain;
    return {fold, clumps + .24f * plume + .28f * carrier.y};
}

int build(const char *out, int workers) {
    size_t count = size_t(n) * m;
    vector<Paint> ink0(count);
    vector<float> psi(count), psi0(count);
    vector<Sample> result(count);
    parallel(workers, [&](int x, int y) {
        auto p = position(x, y);
        psi[x + n * y] = stream(p, false);
        psi0[x + n * y] = stream(p, true);
        ink0[x + n * y].initial = paint(p);
    });
    parallel(workers, [&](int x, int y) {
        int i = x + y * n;
        if (x == 0 || y == 0 || x == n - 1 || y == m - 1)
            return;
        // The image's row index goes south. Curl in physical east and north.
        ink0[i].velocity = P{psi[i + n] - psi[i - n], psi[i + 1] - psi[i - 1]} * (scale * .5f);
        ink0[i].prior = P{psi0[i + n] - psi0[i - n], psi0[i + 1] - psi0[i - 1]} * (scale * .5f);
    });
    auto flow = [&](P p, float t) {
        return interp(ink0, p, [t](const Paint &b) { return mix(b.velocity, b.prior, t); });
    };
    auto dye = [&](P p) { return interp(ink0, p, [](const Paint &b) { return b.initial; }); };
    parallel(workers, [&](int x, int y) {
        auto start = position(x, y);
        P p = start;
        float r = sqrtf(sq((p.x - 73.21f) / 7.74f) + sq((p.y + 22.46f) / 5.52f));
        float spot = 1 - ramp(.90f, 1.18f, r);
        float wake = ramp(45.1f, 48.2f, p.x) * (1 - ramp(60, 65, p.x)) * bell((p.y + 16.51f) / 4.37f);
        if (spot + wake < .0001f)
            return;
        const float dt = 1.f / steps;
        P transport{};
        P wisps = ink<876>(start, 891);
        P fragment = ink<2183>(start + wisps * .091f, 892);
        P glint = ink<3951>(start + wisps * .112f + fragment * .043f, 893);
        float tear = .6f + .5f * ink<332>(start, 894).x;
        p = p + (wisps * .036f + fragment * .021f + glint * .011f) * tear;
        for (int i = 1; i <= steps; i++) {
            P mid = p - flow(p, dt * (i - 1)) * (.5f * dt);
            p = p - flow(mid, dt * (i - .5f)) * dt;
            if (i == steps / 8)
                transport = transport + dye(p) * .27f;
            if (i == steps / 3)
                transport = transport + dye(p) * .43f;
            if (i == steps / 2)
                transport = transport + dye(p) * .52f;
            if (i == steps)
                transport = transport + dye(p) * .71f;
        }
        float volume = .89f + .31f * ink<211>(start, 782).y;
        float light = transport.x * volume;
        P packet = start + wisps * .08f + fragment * .035f + glint * .015f;
        float puff = ramp(.51f, .93f, glint.x + .62f * fragment.y + .46f * ink<6915>(packet, 812).y);
        float cell = ramp(.04f, .79f, transport.y + .15f * wisps.x);
        float bursts = transport.y * volume + .33f * glint.x * tear + 1.06f * puff * cell;
        float gain0 = gain * (spot * .103f + wake * .086f);
        result[x + y * n].light = P{light, bursts} * gain0;
    });
    std::ofstream f(out, std::ios::binary);
    f.write(reinterpret_cast<char *>(result.data()), count * sizeof(Sample));
    return !f.good();
}
bool load(const char *file) {
    std::ifstream f(file, std::ios::binary);
    field.resize(size_t(n) * m);
    f.read(reinterpret_cast<char *>(field.data()), field.size() * sizeof(Sample));
    return f.good();
}
} // namespace tracer
