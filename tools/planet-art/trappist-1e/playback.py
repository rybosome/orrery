"""Sample Orrery's released planar SPK and PCK. Read-only, standard library, v1 pack only."""

from csv import DictReader
from hashlib import sha256
from json import loads
from math import asin, atan2, degrees, hypot, remainder
from pathlib import Path
from statistics import mean
from struct import unpack_from
from sys import argv

STAR_KM = 0.1192 * 695_700
DEFAULT_ROOT = Path(__file__).resolve().parents[3]


def chebyshev(c, x):
    b, a = 0.0, 0.0
    for coeff in c[:0:-1]:
        b, a = coeff + 2 * x * b - a, b
    return c[0] + x * b - a


def readers(data, pack):
    """Return evaluators for the pack's single-summary, little-endian Type 2 segments."""
    assert data[:8] == b"DAF/SPK " and data[88:96] == b"LTL-IEEE"
    assert unpack_from("<ii", data, 8) == (2, 6)
    offset = (unpack_from("<i", data, 76)[0] - 1) * 1024
    assert unpack_from("<3d", data, offset) == (0, 0, 8)

    def reader(first, last):
        start, width, size, count = unpack_from("<4d", data, 8 * (last - 4))
        assert size == 80 and last - first + 1 == count * size + 4

        def planar(et):
            j = min(int(count) - 1, int((et - start) // width))
            row = unpack_from("<80d", data, 8 * (first - 1 + int(size) * j))
            t = (et - row[0]) / row[1]
            assert -1.00000001 <= t <= 1.00000001
            return chebyshev(row[2:28], t), chebyshev(row[54:80], t)

        return planar

    for i in range(8):
        body, center, frame, kind, first, last = unpack_from("<6i", data, offset + 40 + 40 * i)
        assert center == pack["barycenter"]["id"] and frame == pack["frame"]["id"] and kind == 2
        yield body, reader(first, last)


def sample(root, steps_per_day=24):
    folder = root / "custom-kernels/trappist-1"
    pack = loads((folder / "pack.json").read_text())
    model = loads((folder / "model/model.json").read_text())
    kernel = root / "public/static/kernels"
    data = (kernel / pack["kernels"][-1]).read_bytes()
    print("SPK SHA256", sha256(data).hexdigest())
    reader = dict(readers(data, pack))
    bodies = {b["modelBody"]: b["id"] for b in pack["bodies"]}
    spin = model["spin"]
    assert spin["pole_in_model_frame"] == [0, 1, 0] and spin["obliquity_deg"] == 0
    pck = (kernel / pack["kernels"][-2]).read_text().splitlines()
    pm = next(s for s in pck if s.startswith(f"BODY{bodies['e']}_PM"))
    w0, rate, acceleration = map(float, pm.split("(")[1].split(")")[0].split())
    assert acceleration == 0 and abs(360 / rate - spin["period_days"]["e"]) < 1e-10
    clock = model["time"]
    epoch = clock["j2000_jd"] - clock["jd_offset"]
    day = clock["seconds_per_day"]

    def star(date):
        et = (date - epoch) * day
        sx, sz = reader[bodies["star"]](et)
        dx, dz = reader[bodies["e"]](et)
        x, z = sx - dx, sz - dz
        longitude = remainder(degrees(atan2(z, -x)) - w0 - rate * et / day, 360)
        return longitude, hypot(x, z)

    assert abs(star(clock["epoch_minus_offset_days"])[0]) < 1e-6
    errors = []
    with (folder / "validation/epoch-checkpoints.csv").open() as handle:
        for row in DictReader(handle):
            if row["body"] in ("star", "e"):
                et = (float(row["bjd_tdb_minus_2450000"]) - epoch) * day
                x, z = reader[bodies[row["body"]]](et)
                errors.append(hypot(x - float(row["x_km"]), z - float(row["z_km"])))
    assert len(errors) == 10 and max(errors) < 0.002
    print(f"10 star/e position checks, max error {max(errors):.6g} km")
    begin, end = (model["playback"][k + "_minus_offset_days"] for k in ("start", "end"))
    epoch0 = clock["epoch_minus_offset_days"]
    coarse = max(abs(star(epoch0 + i)[0]) for i in range(1601) if begin <= epoch0 + i <= end)
    print(f"Peak absolute substellar offset at validation cadence {coarse:.6f} deg")
    assert round(coarse, 3) == 2.540
    longitude, distance = star((begin + end) / 2)
    print("Initial", longitude, distance, 2 * degrees(asin(STAR_KM / distance)))
    count = round((end - begin) * steps_per_day)
    return [star(begin + i / steps_per_day) for i in range(count)] + [star(end)]


if __name__ == "__main__":
    rows = sample(Path(argv[1]) if len(argv) > 1 else DEFAULT_ROOT)
    print(f"{len(rows)} samples at 1 hr TDB plus end adjustment")
    longitude, distance = zip(*rows)
    print("min   mean   max")
    for label, values in [
        ("substellar deg E", longitude),
        ("range km", distance),
        ("diameter deg", [2 * degrees(asin(STAR_KM / r)) for r in distance]),
    ]:
        print(label, *(round(x, 6) for x in (min(values), mean(values), max(values))))
