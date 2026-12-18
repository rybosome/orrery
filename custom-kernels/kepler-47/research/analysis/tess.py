"""Independent primary eclipse centers from two public TESS SPOC light curves."""

import argparse
from pathlib import Path

import numpy as np
from astropy.io import fits
from astropy.time import Time
from astropy.coordinates import EarthLocation, SkyCoord
from astropy.utils import iers
from scipy.optimize import least_squares

from extract import fetch, retain

VISITS = {
    14: (
        "2019198215352",
        "0150",
        "14154fd128ae3cc3ee22120383b7209618734a5d17ee53eff0d7c1ed09370dff",
    ),
    82: (
        "2024223182411",
        "0278",
        "1b77607a5812487020c4c2ce61b828e99965395b16bd7703a036717f08712c4a",
    ),
}


def fit(t, flux, errors):
    """Symmetric trapezoid and local linear baseline. All widths in days."""

    def residual(params):
        center, half, ramp, depth, offset, slope = params
        shape = np.clip((half - abs(t - center)) / ramp, 0, 1)
        return (flux - offset - slope * t + depth * shape) / errors

    base = np.median(flux)
    result = least_squares(
        residual,
        [0, 0.065, 0.033, 0.16 * base, base, 0],
        bounds=(
            [-0.04, 0.04, 0.01, 0, 0, -np.inf],
            [0.04, 0.09, 0.055, base, np.inf, np.inf],
        ),
    )
    assert result.success and not result.active_mask.any()
    covariance = (
        np.linalg.inv(result.jac.T @ result.jac) * np.sum(result.fun**2) / (len(t) - 6)
    )
    return result.x[0], np.sqrt(covariance[0, 0]), result.x[3] / base


def check_rv_clock(cache, ra, dec):
    """Diagnostic only. Do not replace published BJDs with UT conversions."""
    iers.conf.auto_download = False
    xyz = EarthLocation.from_geocentric(0, 0, 0, unit="m")
    sky = SkyCoord(ra, dec, unit="deg")
    for line in (cache / "t1").read_text().splitlines()[-15:]:
        year, month, day, h, m, sec, bjd, *_ = line.split()
        t = Time(f"{year}-{month}-{day}T{h}:{m}:{sec}", scale="utc", location=xyz)
        lt = t.light_travel_time(sky).to_value("day")
        print(
            bjd,
            "BJD minus geocentric UT with barycentric delay, s",
            round((float(bjd) + 2455000 - t.utc.jd - lt) * 86400, 1),
        )


def measure(cache):
    for sector, (stamp, code, digest) in VISITS.items():
        name = f"tess{stamp}-s{sector:04}-0000000271548206-{code}-s_lc.fits"
        url = f"https://archive.stsci.edu/missions/tess/tid/s{sector:04}/0000/0002/7154/8206/{name}"
        data = fetch(cache, f"s{sector}.fits", url, digest)
        with fits.HDUList.fromstring(data) as hdus:
            assert hdus[0].header["TICID"] == 271548206
            assert (
                hdus[1].header["TIMESYS"] == "TDB"
                and hdus[1].header["BJDREFI"] == 2457000
            )
            if sector == 14:
                check_rv_clock(
                    cache, hdus[0].header["RA_OBJ"], hdus[0].header["DEC_OBJ"]
                )
            table = hdus[1].data
            times = table.TIME + 2000
            flux = table.PDCSAP_FLUX.astype(float)
            err = table.PDCSAP_FLUX_ERR.astype(float)
            good = (table.QUALITY == 0) & np.isfinite(flux) & (err > 0)
            # Loose windows from the published *linear* binary ephemeris, eq. 1.
            for cycle in range(500, 752):
                guess = -36.753863 + cycle * 7.44837568
                window = good & (abs(times - guess) < 0.18)
                if not window.any():
                    continue
                assert window.sum() > 200
                center, sigma, depth = fit(
                    times[window] - guess, flux[window], err[window]
                )
                yield [
                    sector,
                    cycle,
                    window.sum(),
                    f"{guess + center:.8f}",
                    f"{1440 * sigma:.4f}",
                    f"{depth:.4f}",
                ]


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("cache", type=Path)
    parser.add_argument("--write", action="store_true")
    args = parser.parse_args()
    retain(
        "tess", "sector cycle n time error_min depth", measure(args.cache), args.write
    )
