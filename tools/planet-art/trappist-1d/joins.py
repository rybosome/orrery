"""Read baked maps and measure survey registration and feather continuity.

python src/joins.py BUILD
Only BUILD/review/joins.json is written. The samples use the PNGs used by
Cycles. No renderer, compiled terrain program or external ephemeris is needed.
"""

import argparse
import json
from pathlib import Path

import numpy as np
from PIL import Image

Image.MAX_IMAGE_PIXELS = 1024**3
INNER, OUTER = .385, .495
SIDES = ("north", "east", "south", "west")
GRID, ALONG, ACROSS = 128, 513, 40
FIELDS = {"height": "height_m", "albedo": "max_rgb_codes", "normal": "normal_deg"}


def require(test, message):
    if not test:
        raise ValueError(message)


def feather(r):
    t = np.clip((OUTER - r) / (OUTER - INNER), 0., 1.)
    return t**3 * (10 + t * (6*t - 15))


class Map:
    def __init__(self, path):
        self.folder, self.name = path.parent, path.parent.name
        data = json.loads(path.read_text())
        self.w, self.h = data["width"], data["height"]
        self.step, self.radius = data["km_step"], data["radius_km"]
        self.span = self.w * self.step
        self.globe = data["tile_east"] is None
        require(self.step > 0 and self.radius > 0, f"Invalid scale in {path}")
        if self.globe:
            require(self.w == self.h*2 and np.isclose(self.span, 2*np.pi*self.radius),
                    f"Expected 2:1 globe spanning 360 degrees in {path}")
        else:
            require(self.w == self.h, f"Expected square survey in {path}")
            lon, lat = np.deg2rad([data["tile_east"] - 90, data["tile_lat"]])
            up = np.array([np.cos(lat)*np.cos(lon), np.cos(lat)*np.sin(lon), np.sin(lat)])
            east = np.array([-np.sin(lon), np.cos(lon), 0.])
            self.basis = np.array([east, np.cross(up, east), up])

    def rays(self, xy):
        """East/north offsets as fractions of the full gnomonic width."""
        return self.basis[2] + (xy @ self.basis[:2]) * (self.span / self.radius)

    def project(self, q):
        """Return fractional east/north offsets and max-norm distance to survey center."""
        if self.globe:
            x, y, z = q.T
            u = np.arctan2(y, x) / (2*np.pi)
            v = np.arctan2(z, np.hypot(x, y)) / np.pi
            return u, v.clip(1.5/self.h-.5, .5-1.5/self.h), np.zeros_like(u)
        x, y, z = (q @ self.basis.T).T
        factor = self.radius / (self.span * np.maximum(z, .001))
        u, v = x*factor, y*factor
        return u, v, np.where(z > 0, np.maximum(abs(u), abs(v)), np.inf)

    def load(self, key):
        with Image.open(self.folder / (key + ".png")) as img:
            require(img.size == (self.w, self.h), f"{self.name}/{key} size disagrees with bake")
            raw = np.asarray(img)
        expected = (self.h, self.w) if key == "height" else (self.h, self.w, 3)
        require(raw.shape == expected and raw.dtype == ("uint16" if key == "height" else "uint8"),
                f"{self.name}/{key} unexpected format")
        return raw

    def lookup(self, raw, key, u, v):
        # Cycles uses cubic B-spline interpolation for height and linear for color and normal.
        def taps(p, count, wrap):
            i = np.floor(p).astype(int)
            f = (p-i)[:, None]
            if key == "height":
                weights = [(1-f)**3/6, (4-6*f*f+3*f**3)/6, (1+3*f+3*f*f-3*f**3)/6, f**3/6]
                i -= 1
            else:
                weights = [1-f, f]
            return [((i+j) % count if wrap else (i+j).clip(0, count-1), w)
                    for j, w in enumerate(weights)]

        xs = taps((u+.5)*self.w-.5, self.w, self.globe)
        ys = taps((.5-v)*self.h-.5, self.h, False)
        out = np.zeros((u.size, 1 if key == "height" else 3))
        for j, wy in ys:
            for i, wx in xs:
                a = raw[j, i]
                if key == "height":
                    a = a[:, None] * (40000./65535.) - 20000.
                elif key == "albedo":
                    a = LINEAR[a]
                else:
                    a = a/127.5 - 1
                out += a*(wx*wy)
        return out


def linear(x):
    return np.where(x <= .04045, x / 12.92, ((x+.055)/1.055)**2.4)


LINEAR = linear(np.arange(256)/255.)


def display(key, a):
    if key == "albedo":
        return 255*np.where(a <= .0031308, 12.92*a, 1.055*a**(1/2.4) - .055)
    if key == "normal":
        return a / np.maximum(np.linalg.norm(a, axis=-1, keepdims=True), 1e-12)
    return a


def delta(key, a, b):
    if key == "normal":
        return np.rad2deg(2*np.arcsin(np.minimum(1, np.linalg.norm(a-b, axis=-1)/2)))
    return np.max(np.abs(a-b), axis=-1)


def stats(a):
    return np.percentile(a, [50, 95, 99, 100]).round(9).tolist()


def corr(a, b):
    if min(np.ptp(a), np.ptp(b)) < 1.e-10:
        return None
    return round(float(np.corrcoef(a.ravel(), b.ravel())[0, 1]), 8)


def alignment(parent, child, span, resolution):
    """Search for gross rigid errors on block-averaged interior heights.

    A shifted match must improve every spatial block at a resolved displacement
    to count as evidence. A local crater or extra high-frequency detail is not a gate.
    """
    def coarse(a):
        return a.reshape(GRID//2, 2, GRID//2, 2).mean(axis=(1, 3))

    p, c = coarse(parent), coarse(child)
    pitch = 2*INNER*span / len(p)
    center = p[8:56, 8:56]

    def blocks(a):
        return abs(a - center).reshape(4, 12, 4, 12).mean(axis=(1, 3))

    base = blocks(c[8:56, 8:56])
    best, label, span_km = base, "identity", 0.
    for j in range(-8, 9):
        for i in range(-8, 9):
            d = blocks(c[8+j:56+j, 8+i:56+i])
            if d.mean() < best.mean():
                best, label, span_km = d, f"sample child at E {i*pitch:+.3f} N {-j*pitch:+.3f} km", np.hypot(i,j)*pitch
    for flip in (False, True):
        for turn in range(4):
            changed = np.rot90(c[:, ::-1] if flip else c, turn)
            d = blocks(changed[8:56, 8:56])
            if d.mean() < best.mean():
                label = ("flip EW then " if flip else "") + f"rotate {90*turn} degrees CCW"
                best, span_km = d, span
    improved = int((best < base).sum())
    return dict(height_r=corr(parent, child), fit=label, pitch_km=round(pitch, 5),
                original_mae_m=round(float(base.mean()), 5), best_mae_m=round(float(best.mean()), 5),
                improved_blocks_of_16=improved,
                displaced=bool(span_km >= resolution and improved == 16))


class Probe:
    def __init__(self, child, previous):
        self.child = child
        # All four corners must face and fit the parent. Gnomonic edges are
        # straight lines in any other facing tangent plane.
        corners = child.rays(np.array([[-.5,-.5], [-.5,.5], [.5,-.5], [.5,.5]]))
        parent = next(p for p in reversed(previous) if np.max(p.project(corners)[2]) <= .5)
        self.parent = parent
        self.report = dict(parent=parent.name, width_km=child.span, pitch_km=child.step,
                           parent_pitch_km=parent.step, edges={s: {} for s in SIDES})
        # One square grid and four nonoverlapping sectors of the transition.
        # Boundary pairs straddle each endpoint by a full texel and by 1/1000 texel.
        g = ((np.arange(GRID)+.5)/GRID*2-1)*INNER
        grids = [np.stack(np.meshgrid(g, g[::-1]), axis=-1).reshape(-1, 2)]
        along = np.linspace(-1, 1, ALONG)
        rings = np.r_[np.linspace(INNER+1/child.w, OUTER-1/child.w, ACROSS),
                      INNER, OUTER, INNER, OUTER]
        step = np.r_[np.ones(ACROSS+2), .001, .001] / child.w
        across = rings[:, None] + step[:, None]*np.array([-.5, .5])
        v = np.broadcast_to(across[..., None], (*across.shape, ALONG))
        u = (rings-step/2)[:, None, None] * along + np.zeros_like(v)
        for x, y in ((u, v), (v, u), (u, -v), (-v, u)):
            grids.append(np.column_stack((x.ravel(), y.ravel())))
        self.ring_weight = feather(rings[:ACROSS])[:, None, None, None]
        self.xy = np.vstack(grids)
        self.directions = child.rays(self.xy)
        self.weight = feather(np.max(abs(self.xy), axis=1))[:, None]
        # Include a partial parent feather or an overlap with an earlier survey.
        self.stack = []
        for layer in reversed(previous):
            distance = layer.project(self.directions)[2]
            if np.any(distance < OUTER):
                self.stack.insert(0, layer)
            if np.all(distance <= INNER):
                break
        self.report["underlying_layers"] = [p.name for p in self.stack]

    def evaluate(self, key, base, fine):
        n = GRID**2
        if key == "height":
            self.report["registration"] = alignment(base[:n], fine[:n], self.child.span, self.parent.step)
        blended = display(key, base + self.weight*(fine-base))
        p, c = display(key, base), display(key, fine)
        difference = delta(key, c, p)
        field = FIELDS[key]
        self.report.setdefault("inner_residual", {})[field] = stats(difference[:n])
        shape = (4, ACROSS+4, 2, ALONG, -1)
        a, b, f = (z[n:].reshape(shape) for z in (p, c, blended))
        pp, cc = (z[n:].reshape(shape) for z in (base, fine))
        residual = difference[n:].reshape(shape[:-1])
        self.report.setdefault("feather_residual", {})[field] = stats(residual[:, :ACROSS])
        for i, side in enumerate(SIDES):
            d = self.report["edges"][side]
            if key == "height":
                d["feather_height_r"] = corr(a[i,:ACROSS], b[i,:ACROSS])
            out = d[field] = {"feather_residual": stats(residual[i, :ACROSS])}
            # Keep the same two positions, but hold the mix weight fixed at
            # the midpoint. This separates the effect of a changing weight
            # from the gradient of a rim or scarp crossing the transition.
            pa, ch = pp[i, :ACROSS], cc[i, :ACROSS]
            held = display(key, pa + self.ring_weight*(ch-pa))
            mixed_step = delta(key, f[i, :ACROSS, 0], f[i, :ACROSS, 1])
            frozen_step = delta(key, held[:, 0], held[:, 1])
            out["feather"] = dict(blended_step=stats(mixed_step), fixed_weight_step=stats(frozen_step),
                                  abs_step_change=stats(abs(mixed_step-frozen_step)))
            for j, label in enumerate(("inner", "outer", "inner_limit", "outer_limit")):
                # Compare a step across the join with the ordinary step across
                # those same two ground points in the fully weighted layer.
                band = ACROSS+j
                ref = (a if j%2 else b)[i, band]
                jump = delta(key, *f[i, band])
                ordinary = delta(key, *ref)
                out[label] = dict(blended_step=stats(jump), native_step=stats(ordinary),
                                  abs_step_change=stats(abs(jump-ordinary)))


def measure(build):
    maps = [Map(p) for p in sorted(build.glob("*/bake.json"))]
    require(sum(m.globe for m in maps) == 1, "Expected one global atlas")
    maps.sort(key=lambda m: (not m.globe, -m.step, -m.span))
    require(all(m.radius == maps[0].radius for m in maps), "Inconsistent planetary radii")
    probes = [Probe(m, maps[:i]) for i, m in enumerate(maps) if i]
    # Load only one image at a time, even with a 16K global atlas.
    for key in FIELDS:
        values = {}
        for layer in maps:
            raw = layer.load(key)
            for p in probes:
                if layer is p.child:
                    p.evaluate(key, values.pop(p), layer.lookup(raw, key, *p.xy.T))
                elif layer in p.stack:
                    u, v, r = layer.project(p.directions)
                    if p not in values:
                        values[p] = layer.lookup(raw, key, u, v)
                    else:
                        use = r < OUTER
                        old = values[p][use]
                        new = layer.lookup(raw, key, u[use], v[use])
                        values[p][use] = old + feather(r[use])[:, None]*(new-old)
            del raw
    return {p.child.name: p.report for p in probes}


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("build", type=Path)
    build = cli.parse_args().build
    surveys = measure(build)
    failed = [k for k, v in surveys.items() if v["registration"]["displaced"]]
    report = dict(
        atlas="Equirectangular, 90W at matched center. Surveys layered from coarse to fine.",
        samples=dict(interior_grid=GRID, per_side=ALONG, feather_rings=ACROSS),
        units="Physical height m, largest absolute sRGB channel difference in 0-255 codes, angular difference in baked normals (degrees).",
        filters="Level zero. Cubic B-spline height. Bilinear linear-light color and tangent vectors. Normalize after blending.",
        feather="Quintic smootherstep in square radius 0.385 to 0.495 of survey width.",
        statistics="Each array holds median, p95, p99, maximum. Residual compares unblended sources at identical points.",
        crossings="Inner/outer pairs span one child texel. Limit pairs span 0.001 texel. Step change compares absolute blended and native step sizes. Inside the feather, compare with one fixed midpoint weight across each pair.",
        registration="At interior block scale search ±8 samples and eight square symmetries. Fail only for a nonidentity fit of at least one parent pitch improving all 16 blocks.",
        surveys=surveys, displaced=failed,
    )
    out = build / "review/joins.json"
    out.parent.mkdir(exist_ok=True)
    out.write_text(json.dumps(report, indent=2, allow_nan=False) + "\n")
    for name, s in surveys.items():
        reg = s["registration"]
        print(f"{name} on {s['parent']}   height r {reg['height_r']}   best {reg['fit']}   "
              f"MAE {reg['original_mae_m']:.3f} → {reg['best_mae_m']:.3f} m")
        for side, edge in s["edges"].items():
            h, c, n = edge["height_m"], edge["max_rgb_codes"], edge["normal_deg"]
            extra = [max(f[k]["abs_step_change"][3] for k in ("inner","outer")) for f in (h,c,n)]
            middle = [f["feather"]["abs_step_change"][1] for f in (h,c,n)]
            print(f"  {side:5}  feather p95 {h['feather_residual'][1]:7.2f} m "
                  f"{c['feather_residual'][1]:5.2f} codes {n['feather_residual'][1]:6.2f}°"
                  f"   mix step Δ p95 {middle[0]:.3f} m {middle[1]:.3f} codes {middle[2]:.3f}°"
                  f"   edge step Δ max {extra[0]:.3g} m {extra[1]:.3g} codes {extra[2]:.3g}°")
    print(out)
    if failed:
        raise SystemExit(f"Check registration of {failed}")


if __name__ == "__main__":
    main()
