#pragma once
// Nested survey. Evaluate fine fragments, secondaries and scar faces below
// the Nyquist limit of the 1300 km field. The datum and old relief are shared.
// Use a local km grid for the small impact bins. Azimuth is in the thrust frame.
namespace fragments {
using namespace impacts::detail;
constexpr int extent = 180;
vector<Impact> pits;
vector<unsigned> fieldBins[extent * extent];
inline int index(float t) { return clamp(int((t + 180) * .5f), 0, extent - 1); }
void init() {
    Run rng{47838962U};
    for (int family = 0; family < 3; family++) {
        int n = family == 2 ? 1480 : family ? 6600 : 24500;
        float scatter = family == 2 ? 58.f : family ? 128.f : 191.f;
        for (int i = 0; i < n; i++) {
            float offset = sqrtf(rng.next()) * scatter, theta = rng.next() * tau;
            float x = offset * cosf(theta), y = offset * sinf(theta);
            float rad = (family == 2 ? .061f : family ? .078f : .047f) / sqrtf(1 - .959f * rng.next());
            float f = .22f + .76f * rng.next();
            if (offset < 10.9f && rng.next() > .10f)
                continue;
            if (family == 2) {
                if (y > 1 || offset < 16)
                    continue;
                float probability = .9f * gauss((x - .44f * y) / 8) + .8f * gauss((x + .76f * y) / 4);
                if (rng.next() > probability)
                    continue;
            }
            float u = 68.4f + x, v = 1.2f + y;
            P dir = (hub + eastJ * ((u * .819152f + v * .573576f) / 6995.f) +
                     northJ * ((-u * .573576f + v * .819152f) / 6995.f))
                        .unit();
            unsigned idx = pits.size();
            pits.push_back(make({dir.x, dir.y, dir.z}, rad, f, rng.key));
            float pad = 2.15f * rad + .31f;
            for (int r = index(y - pad); r <= index(y + pad); r++)
                for (int c = index(x - pad); c <= index(x + pad); c++)
                    fieldBins[r * extent + c].push_back(idx);
        }
    }
}
void refine(Node &z, P p) {
    Frame a(p);
    float x = a.u - 68.4f, y = a.v - 1.2f;
    float dist = sqrtf(x * x + y * y);
    if (dist > 210)
        return;
    impacts::Result fine{};
    for (auto i : fieldBins[index(y) * extent + index(x)])
        apply(fine, pits[i], {p.x, p.y, p.z});
    float scar = z.thrust / 255.f, debris = z.talus / 255.f, launch = z.ejecta / 255.f;
    float u = x / max(.6f, dist), v = y / max(.6f, dist);
    P frame = rotate(rotate({x, y, 7.9f}));
    float micro = fb(frame * 2.6f, 3, .49f), pieces = fb(rotate(frame) * .76f, 5, .54f);
    float clasts = fb(rotate(frame) * .32f, 4, .47f);
    float cracks = fb(rotate(P{x * .36f + clasts * .5f, y * .21f, 12 + .29f * pieces}), 4);
    float lens =
        smooth(-.26f, .06f, fb(rotate(P{x * .22f, y * .54f, 3 + pieces * .42f}), 3) + cracks * .16f);
    float heights =
        fb(P{u * 24 + .24f * clasts, v * 24 + .26f * pieces, dist * .40f}, 4, .46f) * smooth(8, 11, dist);
    float ray = smooth(11, 16, dist) * gauss((dist - 17) / 27);
    float bowl = smooth(11, 5, dist);
    float crest = gauss((dist - 10.5f) / 1.7f);
    float toe = gauss((dist - 12) / 7);
    float ledges = ::sat(scar + debris * .38f + toe * .75f);
    float concentration = ::sat(.27f + .65f * cracks + .55f * pieces + .42f * micro);
    float angular = gauss((cracks + .19f * micro) * 10);
    float slab = ledges * (.018f * (lens - .55f) + .011f * cracks - .009f * angular + .016f * clasts);
    float particles =
        (.0051f * micro + .0078f * pieces) * (1 + .88f * ledges + .34f * launch - .51f * bowl);
    float fragments =
        toe * (.009f * pieces + .008f * heights + .004f * micro + .012f * (concentration - .5f));
    float grooved = ray * heights * (.001f + .007f * launch);
    z.h += slab + particles + fragments + grooved + fine.km * .83f;
    P rock{float(z.r), float(z.g), float(z.b)};
    rock = rock *
           (1 + .041f * pieces + .037f * micro + .036f * clasts + .046f * ledges * (lens - angular - .52f) +
            .065f * heights * launch + .09f * fine.rim - .24f * fine.floor);
    rock = blend(rock, {235, 205, 175},
                 ::sat(.12f * concentration * ledges + .44f * fine.ejecta + .13f * crest * heights));
    z.r = tone(rock.x);
    z.g = tone(rock.y);
    z.b = tone(rock.z);
    z.rough = tone(z.rough + micro * 9 + clasts * 5 - 6 * ledges);
    z.young = max(z.young, mask(fine.rim + fine.floor));
    z.ejecta = max(z.ejecta, mask(fine.ejecta));
}
} // namespace fragments
