#pragma once
// Reverse faults. Y is positive to the uplifted side of each curved trace.
// A local coordinate system ties the regional collapse, talus and pit together.
struct Fold {
    float height = 0, bare = 0, cap = 0, apron = 0, shatter = 0, slip = 0, layer = 0;
};
struct Frame {
    float x, y, u, v;
    explicit Frame(P p) {
        x = R * p.dot(eastJ);
        y = R * p.dot(northJ);
        u = .819152f * x - .573576f * y;
        v = .573576f * x + .819152f * y;
    }
};
inline Fold tectonics(P p, P km, P wr, const Fault *fault, uint32_t active, float local, float meso,
                      float fine, float grain) {
    Fold out;
    if (!active)
        return out;
    float mass = fb(rotate(km) * .0044f + wr * .46f, 4, .5f);
    float transverse = fb(rotate(km) * .0097f + wr * .51f, 5, .43f);
    float slip = .52f * wr.z + .23f * wr.y + .2f * mass;
    float clefts = fb(P{km.y * .0023f + km.z * .0034f, km.z * .0068f, km.x * .0034f} + wr * .12f, 5, .5f);
    float gouge = gauss((clefts + .16f * transverse) * 13);
    Frame at(p);
    while (active) {
        int i = __builtin_ctz(active);
        active &= active - 1;
        auto &f = fault[i];
        float r = f.width, cap = sqrtf(f.range2) * R;
        float envelope = smooth(1.78f * r + 41, .87f * r, cap);
        if (!envelope)
            continue;
        float along2 = max(0.f, cap * cap - f.side * f.side);
        envelope *= smooth(sqr(40 + 1.27f * r), sqr(.22f * r), along2);
        float major = sat(r / 270.f), minor = min(1.f, r / 84.f);
        float big = (i <= 9 && (i == 1 || i == 7 || i == 4));
        float b = envelope * (.65f * major + .35f * minor) * (.96f + .24f * mass + .23f * wr.x);
        float frontStrength = (1 + .32f * big) * (i == 7 ? 1.10f : 1.f);
        b *= frontStrength;
        float side = f.side + slip * min(102.f, .48f * r) + transverse * 19.f + fine * 3.7f;
        float width = r * (.90f + .22f * wr.y) + 14;
        if (i == 1 && local > 0) {
            float trace = fb({at.u * .021f + .12f * wr.y, 3.4f + at.v * .012f, 19}, 5, .47f);
            // Unequal throws on opposite sides of a cross-fault.
            float shift =
                3.4f * smooth(-49, -36, at.u) - 4.5f * smooth(-13, -3, at.u) + 4.2f * smooth(61, 65, at.u);
            side = mix(side, at.v + shift + trace * 9.7f + fine * 1.82f + grain * .41f, local);
        }
        float t = side / width;
        float megascale = fb(rotate(km) * .0031f + wr * .27f, 4);
        float sliver = gauss((t + .39f + megascale * .19f) / .52f);
        float bank = smooth(-1.58f, -.48f, t) * smooth(1.54f, .4f, t);
        float outcrop = bank * smooth(-.1f, .16f, -t - .27f + megascale * .11f + .063f * meso);
        float face = gauss((t + .15f + .1f * megascale) / .49f) * (.86f + .21f * transverse + .069f * fine);
        float front = smooth(-.207f, .074f, t);
        float rise = front * smooth(1.61f, .2f, t);
        float tip = smooth(-.8f, .14f, t) * smooth(1.6f, .03f, t);
        float upl = 2.34f * rise + .84f * tip - .41f * gauss((t + .48f) / .32f);
        float cut = 0, armor = 0, dust = 0;
        for (int k = -1; k <= 2; ++k) {
            float phase = transverse * .23f + mass * .41f + wr.y * .45f;
            float channel = fb(km * .009f + P{2.3f * k, 1.63f * k + .14f, 3.1f}, 4, .54f);
            float q = side - width * (.33f * k + .12f * phase * k) - channel * (k == 0 ? 4.32f : 21.f);
            float height = (k == 0 ? 1.23f : .91f) * (.92f + .47f * channel + .34f * phase);
            float extent = min(width, 110.f);
            if (k == 0 && i == 1)
                height = mix(height, .88f + .19f * channel + .09f * fine, local);
            height *= k == 0 ? 1 : smooth(-.79f, .44f, channel + .26f * mass);
            float w = 4 + minor * 7.7f;
            float plane = smooth(-1.9f * w, .56f * w, q) * smooth(extent, .08f * extent, q);
            upl += height * (plane + .16f * gauss((q - 1.03f * w) / w));
            float here = smooth(-4.8f * w, -1.35f * w, q) * smooth(1.18f * w, -.09f * w, q);
            cut += height * here;
            armor += height * gauss((q - 1.38f * w) / (1.18f * w));
            dust += height * gauss((q + 4 * w + fine * w) / (3.4f * w));
        }
        float bed = smooth(-1.24f, -.19f, t) * smooth(1.52f, .06f, t);
        float recess = .64f * transverse + .38f * meso + .19f * fine - .64f * gouge + .17f * grain;
        float slab = smooth(.04f, .43f, transverse + .31f * wr.z + .19f * meso) - .39f;
        upl += bed * ((i == 7 ? .47f : .68f) * recess + slab * .93f) + bank * megascale * .49f -
               .57f * outcrop;
        float rough = bed * (.15f + .28f * gouge);
        if (i == 1 && local > 0) {
            float sk = mix(side, at.v + meso * 6 + wr.y * 13, smooth(20, 105, abs(at.v)));
            float along = at.u + 6 * meso + 2 * fine + .44f * grain;
            // Junction fan. The old upper plate survives on nested shelves
            // with variable separation. Convex breaks shed individual fans
            // from their base as blocks rotate away from the thrust.
            float fracture = fb(P{along * .043f, at.v * .023f, -32}, 6, .55f);
            float crosscut =
                fb(P{along * .021f + at.v * .014f, -103 + at.v * .014f, 3 + .18f * wr.z}, 5, .49f);
            float block = fb(P{at.u * .006f, at.v * .0083f, 14}, 4);
            float shear = fb(P{at.u * .011f, at.v * .037f, 7}, 5, .53f);
            float capRock = fb(P{at.u * .056f, at.v * .083f, -1}, 4, .55f);
            float bench = sk + 3.6f * fracture + fine * 1.1f + 5.2f * crosscut;
            float scarp = .93f * smooth(-58, 39, sk) + .46f * smooth(-28, 112, sk);
            float raised = 0, exposure = 0, toe = 0;
            for (int k = -3; k <= 4; k++) {
                float offset = k * (k < 0 ? 15.f : 22.f);
                float width = k == 0 ? 5.8f : 4.6f + 1.2f * k * .5f;
                float roll = fb(P{along * .017f + at.v * .009f, at.v * .021f, (k + 9) * 17.4f}, 5, .52f);
                float relief = k == 0 ? .72f : .39f * smooth(-.75f, .49f, roll + .5f * crosscut);
                if (k == 4 || k == -3)
                    relief *= .56f;
                float dy =
                    k == 0 ? bench : sk - offset + roll * 18 + 11 * block + 5 * fracture + 3 * capRock;
                float crest = gauss((dy - .71f * width) / (.74f * width));
                float apron = gauss((dy + 2.4f * width) / (2.16f * width));
                float facets = smooth(-.58f, .41f, fracture + roll + .52f * capRock);
                scarp += relief *
                         (smooth(-2.8f * width, .42f * width, dy) * .52f +
                          .48f * smooth(-.62f * width, .34f * width, dy) + .15f * crest +
                          .36f * apron * facets) *
                         smooth(184, 29, dy);
                raised += relief * crest;
                exposure += relief * gauss((dy + .65f * width) / (1.27f * width));
                toe += relief * apron;
            }
            float slips = smooth(-1.4f, -.17f, sk / 49) * smooth(2.64f, .03f, sk / 49);
            float slump = gauss((crosscut + .13f * capRock) * 8);
            float fractureHeight = .21f * smooth(-.1f, .08f, shear + .52f * block + .33f * fracture);
            float upper = smooth(-13, 35, sk);
            // Two major crests continue into the broader imbricate belt.
            // Leave the old plate visible in the overlap with the inland trace.
            float inner = sk - 98 + 32 * block + 15 * meso + 6 * fine;
            float toes = sk + 75 + 21 * block + 14 * meso + 5 * shear;
            float high = smooth(-.44f, .27f, meso + .69f * block + .21f * fracture);
            float worn = smooth(-.55f, .6f, crosscut + .46f * block - .86f * meso);
            scarp += .78f * smooth(-13, 5, inner) * smooth(106, 9, inner) * (.28f + .72f * high);
            scarp += .41f * smooth(-16, 3, toes) * smooth(82, 10, toes) * worn;
            exposure +=
                .48f * gauss((inner + 5) / 13) * (.39f + .61f * high) + .41f * gauss(toes / 9) * worn;
            raised += .77f * gauss((inner - 11) / 12) * high + .31f * gauss((toes - 4) / 12) * worn;
            float fragments = fb(P{.16f * along, .055f * at.v, 38 + .25f * meso}, 4, .57f);
            toe *= sat(.74f + .43f * fragments + .36f * fracture);
            float wedge =
                smooth(-49, -19, sk) * smooth(8, -5, sk) * sat(.36f + .56f * fragments + .33f * fracture);
            float shale = upper * (.095f * meso + .073f * fine + .114f * crosscut + .048f * grain +
                                   .127f * shear + .24f * block);
            float disturb = .063f * grain + .061f * fine - .13f * slump + .094f * fracture +
                            .09f * capRock + .027f * gouge;
            float plateau = smooth(-18, 151, at.v);
            float basement = bank * (.88f + .23f * mass + .15f * meso) + 1.77f * plateau;
            float plane = smooth(.01f, .16f, block + .32f * meso + .21f * capRock + .12f * fine);
            basement += plateau * (.42f * plane + .31f * meso + .19f * shear);
            upl = mix(upl,
                      scarp + shale + basement + slips * fractureHeight + .24f * wedge +
                          disturb * sat(.67f * slips + toe + exposure),
                      local);
            b = mix(b, 1.f, local);
            cut = mix(cut, .91f * exposure + .54f * slips + .091f * upper, local);
            bed *= 1 - .84f * local;
            armor = mix(armor, raised * 1.68f, local);
            dust = mix(dust, toe + .47f * slips + .54f * wedge, local);
            rough = mix(rough, .14f * exposure, local);
            out.layer = local * sat(.11f * upper + .52f * slips + .21f * shear + .26f * meso +
                                    .16f * crosscut + .17f * fine + .34f * plateau * plane);
        }
        if (i == 1) {
            cut += .44f * face * (1 - .8f * local);
            out.layer = max(out.layer, bank * envelope * sat(b) *
                                           (.90f + .29f * megascale + .31f * transverse + .17f * slab) *
                                           (.99f - .46f * local));
        } else if (i == 7) {
            cut += .62f * face;
            out.layer = max(out.layer, envelope * bank * sat(b) *
                                           (.81f + .22f * megascale + .26f * transverse + .16f * slab));
        }
        out.height += b * upl;
        out.bare = max(out.bare, sat(b * (bed * (.38f + .20f * mass + .26f * meso + .29f * slab) +
                                          .42f * cut + .18f * sliver * (1 - local))));
        out.cap = max(out.cap, sat(b * armor * .68f));
        out.apron = max(out.apron, sat(dust * b * .6f));
        out.shatter = max(out.shatter, sat(b * (bed * (gouge + .32f * abs(fine)) + rough)));
        if (i == 1)
            out.slip = sat(b * front * 1.35f);
    }
    return out;
}
struct Relic {
    float height, rim, floor;
};
inline Relic relicProfile(P p, P km, P wr, float meso, float fine, Fold f, float local, float d) {
    float x = R * p.dot(eastG), y = R * p.dot(northG);
    Frame a(p);
    float perturb = fb(rotate(km) * .003f, 5, .51f);
    float reach = smooth(986, 90, (p - hub).len() * R);
    float s = d - 807.f + 14 * wr.x + 10 * meso + 4 * fine + 12 * perturb - 114 * reach;
    float localArc = a.y - .56f * (a.x + 54) + .00081f * sqr(a.x + 54) + 9 * meso + 2.6f * fine;
    // The local arc is a separate remnant of the shattered rim.
    s += f.slip * 32;
    float survival = (.94f + .36f * meso + .45f * perturb + .21f * fine) * smooth(847, 320, x - y * .39f);
    survival = sat(survival) * (1 - .84f * f.bare) * (1 - smooth(530, 307, (p - hub).len() * R));
    survival *= .41f + .76f * smooth(-.57f, .27f, wr.z + meso + .26f * fine);
    float shelf = gauss((s - 23) / 63);
    float lip = gauss(s / (18 + 5 * wr.y));
    float rim = lip + gauss((s + 31 + 7 * meso) / 13) * .4f + .23f * shelf;
    float depth = smooth(45, -62, s);
    float relief =
        survival * (2.94f * rim + .83f * shelf + .29f * fine * shelf - .57f * gauss((s + 35) / 18)) -
        .62f * depth;
    float localRim = gauss(localArc / 4.3f) + .48f * gauss((localArc - 4) / 22);
    float restore = smooth(15, -21, a.v) * sat(.47f + .65f * meso + .63f * fine + .19f * wr.x);
    relief += local * restore * (.44f * localRim - .17f * gauss((localArc + 9) / 8));
    return {relief * smooth(1240, 990, d), sat(survival * rim + .54f * local * restore * localRim), depth};
}
inline void cutNotch(float &h, P &col, P p, float grain, float fine, float &young, float &eject) {
    Frame a(p);
    float x = a.u - 68.4f, y = a.v - 1.2f;
    float dist = sqrtf(x * x + y * y);
    if (dist > 84)
        return;
    float d = dist + .37f * grain + .41f * fine;
    float floor = smooth(10.6f, 6, d);
    float lip = gauss((d - 10.7f) / 1.29f);
    float shoulder = gauss((d - 13.8f) / 3.3f);
    float u = x / max(.7f, dist), v = y / max(.7f, dist);
    float streak = fb(P{u * 8, v * 8, dist * .062f}, 4, .61f);
    float filament = fb(P{u * 23, v * 23, dist * .031f}, 4, .6f);
    float plume = smooth(10, 14, d) * gauss((d - 13) / (26 + 8 * streak + 5 * filament - 7 * v)) *
                  sat(.22f + .43f * streak + .17f * fine - .54f * v + .34f * filament - .19f * u);
    h = mix(h, -.46f + .12f * fine + .05f * grain, floor * .68f) + .34f * lip + .11f * shoulder +
        .059f * plume;
    col = blend(col, {128, 103, 84}, floor * .65f);
    col = blend(col, P{224, 207, 185} * (1 + .051f * grain),
                sat(.85f * lip + .42f * shoulder + .71f * plume));
    young = max(young, sat(lip + floor));
    eject = max(eject, sat(shoulder + plume));
}
