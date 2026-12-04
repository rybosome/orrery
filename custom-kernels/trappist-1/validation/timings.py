"""Validate the nominal integration against the source model and both timing datasets."""

import argparse
import csv
import math

import numpy as np
import spiceypy
from dynamics import (
    BODIES,
    CLOCK,
    DAY,
    EPOCH,
    HERE,
    KM,
    MODEL,
    MODEL_DIR,
    NAMES,
    csv_text,
    from_jacobi,
    nominal,
    retain,
    state,
)

RAW = HERE.parent / "research/raw/agol-2021"
RESULTS = HERE.parent / "research/results"


def midtime(sim, planet, left, old_x, new_x):
    """Refine a bracketed edge-on transit on a scratch copy, leaving the orbit untouched."""
    right = sim.t
    t = left + (right - left) * (-old_x) / (new_x - old_x)
    probe = sim.copy()
    for _ in range(12):
        probe.integrate(t)
        star, body = probe.particles[0], probe.particles[planet]
        x = body.x - star.x
        dt = x / (body.vx - star.vx)
        if abs(dt) < 1e-10:
            if body.z <= star.z:
                raise ValueError("Root is on the far side of the star")
            return EPOCH + t
        if x < 0:
            left = t
        else:
            right = t
        t = t - dt if left < t - dt < right else (left + right) / 2
    raise ValueError("Transit root did not converge")


def integrate(epsilon, scan_days, duration):
    sim = nominal(epsilon)
    particles = sim.particles
    previous = [p.x - particles[0].x for p in particles]
    times = [[] for _ in NAMES[1:]]
    daily = [state(sim)]
    steps_per_day = round(1 / scan_days)
    for step in range(1, duration * steps_per_day + 1):
        left = sim.t
        sim.integrate(step / steps_per_day)
        star = particles[0]
        for i in range(1, len(NAMES)):
            x = particles[i].x - star.x
            if previous[i] < 0 <= x:
                times[i - 1].append(midtime(sim, i, left, previous[i], x))
            previous[i] = x
        if step % steps_per_day == 0:
            daily.append(state(sim))
    return list(map(np.asarray, times)), np.array(daily)


def observations():
    groups = [[] for _ in NAMES[1:]]
    for p, epoch, date, sigma in np.loadtxt(
        RAW / "T1_timings_20191203.txt", delimiter=","
    ):
        groups[int(p) - 1].append((int(epoch), date, sigma))
    return groups


def verify_clock():
    playback = MODEL["playback"]
    with spiceypy.KernelPool(str((MODEL_DIR / playback["lsk"]).resolve())):
        for side in ("start", "end"):
            et = spiceypy.str2et(playback[f"{side}_utc"].removesuffix("Z"))
            reduced = et / DAY + (CLOCK["j2000_jd"] - CLOCK["jd_offset"])
            assert abs(reduced - playback[f"{side}_minus_offset_days"]) * DAY < 1e-5


def substellar_longitude(track, elapsed, pole, period):
    """East longitude of the star for a prograde, uniform right-handed spin."""
    prime = track[0] / np.linalg.norm(track[0])
    east = np.cross(pole, prime)
    assert abs(prime @ pole) < 1e-14 and abs(np.linalg.norm(east) - 1) < 1e-14
    angle = np.arctan2(track @ east, track @ prime) - elapsed * math.tau / period
    return np.degrees(np.arctan2(np.sin(angle), np.cos(angle)))


def write_checkpoints(start, end, check):
    dates = sorted({EPOCH, start, (start + end) / 2, end, EPOCH + 1600})
    sim = nominal(1e-12)
    checkpoints = []
    for date in dates:
        sim.integrate(date - EPOCH)
        snapshot = state(sim) * np.array([KM] * 3 + [KM / DAY] * 3)
        for name, s in zip(NAMES, snapshot):
            checkpoints.append(
                [
                    f"{date:.12f}",
                    name,
                    *(f"{v:.4f}" for v in s[:3]),
                    *(f"{v:.9f}" for v in s[3:]),
                ]
            )
    retain(
        "epoch-checkpoints.csv",
        csv_text(
            "bjd_tdb_minus_2450000 body x_km y_km z_km vx_km_s vy_km_s vz_km_s",
            checkpoints,
        ),
        check,
    )


def verify_epoch():
    sim = nominal()
    initial = state(sim)
    mass = np.array([p.m for p in sim.particles])
    assert np.max(np.abs(mass @ initial)) < 1e-16
    draw = [
        [
            float(b[k])
            for k in (
                "mass_over_star",
                "period_d",
                "transit_d",
                "e_cos_omega",
                "e_sin_omega",
            )
        ]
        for b in BODIES[1:]
    ]
    assert np.max(np.abs(state(from_jacobi(draw)) - initial)) < 2e-12
    return initial, mass


def run(check):
    verify_clock()
    initial, mass = verify_epoch()
    # Both integrations extend through the last withheld JWST observation.
    with (RESULTS / "jwst-observations.csv").open() as f:
        jwst = list(csv.DictReader(f))
    duration = (
        math.ceil(max(float(r["bjd_tdb_minus_2450000"]) for r in jwst) - EPOCH) + 1
    )
    coarse, daily = integrate(1e-9, 0.25, duration)
    fine, refined = integrate(1e-12, 0.125, duration)
    delta = daily - refined
    pos_km = np.linalg.norm(delta[:, :, :3], axis=2).max(axis=0) * KM
    vel_km_s = np.linalg.norm(delta[:, :, 3:], axis=2).max(axis=0) * KM / DAY
    assert np.isfinite(refined).all() and np.isfinite(daily).all()
    assert max(pos_km) < 1 and max(vel_km_s) < 1e-5
    assert np.max(np.abs(np.einsum("i,tic->tc", mass, refined))) < 1e-12

    references = np.loadtxt(RAW / "T1_maxlike_tt.txt")
    fitted = observations()
    start, end = [
        MODEL["playback"][k]
        for k in ("start_minus_offset_days", "end_minus_offset_days")
    ]
    first = [min(row[1] for row in planet) for planet in fitted]
    last = [max(row[1] for row in planet) for planet in fitted]
    survey = [min(first), max(last)]
    common = [max(first), min(last)]
    assert np.allclose(survey, MODEL["validation"]["survey_window"], rtol=0, atol=1e-8)
    assert np.allclose(common, MODEL["validation"]["common_window"], rtol=0, atol=1e-8)
    assert survey[0] <= start < end <= survey[1]
    periods = {}
    elapsed = np.arange(len(refined))
    within_playback = (start <= EPOCH + elapsed) & (EPOCH + elapsed <= end)
    pole = np.array(MODEL["spin"]["pole_in_model_frame"])
    assert np.isclose(pole @ pole, 1)
    rows, holdouts = [], []
    for i, name in enumerate(NAMES[1:]):
        times = fine[i]
        assert len(coarse[i]) == len(times)
        step_error = np.max(np.abs(coarse[i] - times)) * DAY
        ref = references[references[:, 0] == i + 2]
        fit_times = times[times <= EPOCH + 1600]
        assert np.array_equal(ref[:, 1], np.arange(1, len(fit_times) + 1))
        ref_error = np.abs(fit_times - ref[:, 2]) * DAY
        signed, normalized, offsets = [], [], set()
        for epoch, date, sigma in fitted[i]:
            event = int(np.argmin(abs(fit_times - date)))
            offsets.add(event + 1 - epoch)
            diff = date - fit_times[event]
            signed.append(diff * DAY)
            normalized.append(diff / sigma)
        assert len(offsets) == 1

        selected = times[(start <= times) & (times <= end)]
        centered = np.arange(len(selected)) - (len(selected) - 1) / 2
        periods[name] = round(
            float(centered @ (selected - selected.mean()) / (centered @ centered)), 10
        )
        toward_star = refined[:, 0, :3] - refined[:, i + 1, :3]
        orbital_pole = np.cross(-toward_star[0], initial[i + 1, 3:] - initial[0, 3:])
        assert np.allclose(
            orbital_pole / np.linalg.norm(orbital_pole), pole, atol=1e-14
        )
        longitude = substellar_longitude(
            toward_star, elapsed, pole, MODEL["spin"]["period_days"][name]
        )
        assert abs(longitude[0]) < 1e-12
        rows.append(
            [
                name,
                len(ref),
                f"{step_error:.6f}",
                f"{pos_km[i + 1]:.6f}",
                f"{vel_km_s[i + 1]:.9f}",
                f"{np.max(ref_error):.3f}",
                len(signed),
                f"{np.median(signed):.2f}",
                f"{np.median(np.abs(signed)):.2f}",
                f"{max(map(abs, signed)):.2f}",
                sum(abs(z) > 3 for z in normalized),
                offsets.pop(),
                f"{abs(longitude[within_playback]).max():.3f}",
            ]
        )
        for row in (r for r in jwst if r["planet"] == name):
            date = float(row["bjd_tdb_minus_2450000"])
            j = int(np.argmin(abs(times - date)))
            diff = date - times[j]
            assert abs(diff) < periods[name] / 4
            holdouts.append(
                [
                    name,
                    row["measurement_in_paragraph"],
                    j + 1,
                    row["bjd_tdb_minus_2450000"],
                    row["sigma_days"],
                    f"{times[j]:.9f}",
                    f"{diff * 1440:.4f}",
                ]
            )
        assert step_error < 0.1 and ref_error.max() < 1
        print(
            f"{name}: max vs published {ref_error.max():.3f} s, numerical {step_error:.5f} s"
        )

    print("Spin periods (days):", periods)
    if any(
        abs(MODEL["spin"]["period_days"][p] - period) > 1.1e-10
        for p, period in periods.items()
    ):
        raise ValueError("Adopted spin periods differ from measured slopes")
    assert sum(int(r[1]) for r in rows) == 2764 and sum(int(r[6]) for r in rows) == 447
    assert len(holdouts) == 23
    retain(
        "timing-summary.csv",
        csv_text(
            "planet model_events refinement_max_s refinement_max_km "
            "refinement_max_km_s source_max_abs_s measured_events obs_median_signed_s "
            "obs_median_abs_s obs_max_abs_s obs_beyond_3sigma model_index_minus_obs_epoch spin_max_abs_lon_deg",
            rows,
        ),
        check,
    )
    retain(
        "jwst-holdout.csv",
        csv_text(
            "planet measurement model_index obs_d sigma_obs_d model_d obs_minus_model_min",
            holdouts,
        ),
        check,
    )

    write_checkpoints(start, end, check)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--check", action="store_true", help="verify retained results without rewriting"
    )
    run(parser.parse_args().check)
