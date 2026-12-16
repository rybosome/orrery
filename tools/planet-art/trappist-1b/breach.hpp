// Regional intervention, in kilometres, east (bx), north (by).
// A converging set of lava distributaries leaves a chain of inset terraces.
// These are the separate local eruptions within the larger mapped field.
struct Inlet {
    float step = 0, lum = 0, lavaRough = 0, scar = 0, trace = 0;
};
Inlet distributaries(float bx, float by, P km, P wr, float mineral) {
    Inlet a;
    float u = bx + .48f * by;
    float v = by - .48f * bx;
    float d0 = noise({u * .0016f, v * .0034f, 5.1f});
    float w = v - .43f * mineral + 27 * d0 + 13 * sinf(u * .008f - 2 * d0) + .000134f * u * u;
    float over = fb({u * .005f, w * .017f, 3.1f}, 5, .535f);
    float under = fb({u * .013f, w * .043f, 1.8f}, 5, .50f);
    float jag = fb(km * .45f, 4, .51f);
    float advection = 13.7f * over + 4.2f * under + 5.2f * mineral + 1.1f * jag;
    float s = w + advection;
    // The same surface extends through the break in the old crater wall.
    // Younger deposits come from the east and open out toward the west.
    auto tongue = [&](float head, float center, float width, float phase, float tilt, float contrast,
                      float rise, float rough) {
        float along = u - head;
        float y = s - center - tilt * along - 19 * sinf(u * .0087f + phase) -
                  11 * noise({u * .011f, phase, 2.4f});
        float r = (width + 14 * noise({u * .0047f, phase, 2.5f}) + 6 * over);
        float side = r - abs(y), end = along + 2 * advection + 3 * mineral;
        float dist = min(side, end);
        if (dist < -27)
            return;
        // Rounding at the toe. Narrower outrunners occur along just part of the front.
        float z = min(along - r * .96f, 0.f);
        dist = r - sqrtf(sqr(y) + sqr(z));
        if (dist < -27)
            return;
        float scallop = fb({u * .048f, v * .04f, 2.4f * phase}, 4, .6f);
        dist += 4 * scallop + 1.7f * jag;
        float cover = smooth(-.45f, 1.2f, dist);
        float lip = gauss((dist - 1.65f) / 1.48f);
        float shoulder = gauss((dist - 6 - 2 * scallop) / 2.5f);
        float braid = gauss((dist - 14 - 7 * under) / .91f) * smooth(-.13f, .3f, over);
        float outside = gauss((dist + 1.4f) / 1.2f);
        a.step +=
            1.40f * rise *
            (.82f * cover + .18f * smooth(2, 18, dist) + .13f * lip + .17f * shoulder + .21f * braid);
        a.lum = mix(a.lum, contrast + under * 1.25f, .87f * cover) + lip * 11 + shoulder * 2.9f +
                braid * 6.3f - 5 * outside;
        a.scar = mix(a.scar, lip + .6f * shoulder + .5f * braid, max(lip, cover));
        a.lavaRough = mix(a.lavaRough, rough, cover);
    };
    tongue(-1020, -112, 272, 8, .10f, -4, .071f, .3f);
    tongue(-932, 249, 113, 4, -.013f, 4, .089f, .32f);
    tongue(-575, 203, 57, 12, -.089f, -6, .058f, .14f);
    tongue(-430, -206, 107, 3, .09f, 5, .074f, .51f);
    tongue(-935, -26, 91, 11, -.031f, -9, .08f, .14f);
    tongue(-481, -25, 52, 5, .029f, -2, .073f, .56f);
    tongue(-272, -108, 39, 7, .018f, -8, .074f, .4f);
    tongue(-300, 81, 34, 13, .060f, 4, .059f, .36f);
    tongue(-610, 326, 64, 10, -.023f, 6, .071f, .29f);
    tongue(-810, -390, 97, 9, .063f, -3, .06f, .095f);
    // Joint sets at cooling fronts plus stretched lines in smooth interiors.
    float wind = fb({u * .007f, w * .111f + .08f * advection, .03f * km.x}, 4, .49f);
    float wedge = abs(noise({u * .006f, w * .018f, 7.3f}));
    float branch = gauss((w + 56 + .077f * u + 4.1f * under + 12 * d0) / 1.18f) * smooth(60, 240, u);
    float line = gauss((w + 62 + .068f * u + 3.4f * under + 12 * d0) / .72f) * smooth(-43, 122, u);
    a.trace = (.87f * branch + .67f * line) * smooth(670, 164, u) +
              .13f * gauss(15 * wind) * smooth(.3f, .67f, wedge);
    a.step += .019f * wind + (.011f + .029f * a.lavaRough) * jag - .041f * a.trace;
    a.lum += 2.5f * wind + 3.7f * jag + 1.1f * over - a.trace * 7;
    return a;
}
