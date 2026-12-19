"""Reconstruct Table 7 from Table 8, without REBOUND or a fitted transform."""

from pathlib import Path
import numpy as np

RESULTS = Path(__file__).resolve().parents[1] / "results"
G = 0.01720209895**2


def table(name):
    return np.loadtxt(RESULTS / f"{name}.csv", delimiter=",", skiprows=1, dtype=str)


def reconstruct(masses, elements):
    # Coordinates of the exterior object relative to all preceding objects.
    states = np.zeros((5, 6))
    for j, row in enumerate(elements, 1):
        a, e = row[:2]
        inc, w, node, f, mean, longitude = np.radians(row[2:])
        mu = G * masses[: j + 1].sum()
        beta = np.sqrt(1 - e**2)
        anomaly = np.arctan2(beta * np.sin(f), e + np.cos(f))
        assert abs(np.sin((anomaly - e * np.sin(anomaly) - mean) / 2)) < 1e-12
        assert abs(np.sin((longitude - f - w - node) / 2)) < 1e-12
        print(
            "longitude minus M+w+node (deg)",
            np.degrees(np.angle(np.exp(1j * (longitude - mean - w - node)))),
        )
        axis = np.array([np.cos(node), np.sin(node), 0])
        transverse = np.array(
            [-np.sin(node) * np.cos(inc), np.cos(node) * np.cos(inc), np.sin(inc)]
        )
        pole = np.cross(axis, transverse)
        assert pole[1] < -0.999
        print(j, "pole", pole, "period", 2 * np.pi * np.sqrt(a**3 / mu))
        p = axis * np.cos(w) + transverse * np.sin(w)
        q = np.cross(pole, p)
        r = a * (1 - e**2) / (1 + e * np.cos(f)) * (p * np.cos(f) + q * np.sin(f))
        v = np.sqrt(mu / (a * (1 - e**2))) * (-p * np.sin(f) + q * (e + np.cos(f)))
        states[j] = np.average(states[:j], axis=0, weights=masses[:j]) + np.r_[r, v]
    return states - np.average(states, axis=0, weights=masses)


if __name__ == "__main__":
    snapshot, orbital = table("states"), table("jacobi")
    assert "".join(snapshot[:, 0]) == "ABbdc" and "".join(orbital[:, 0]) == "Bbdc"
    masses = snapshot[:, 1].astype(float)
    states = snapshot[:, 2:].astype(float)
    print("weighted sums", masses @ states)
    np.testing.assert_allclose(masses @ states, 0, atol=1e-16)
    delta = reconstruct(masses, orbital[:, 1:].astype(float)) - states
    print("reconstructed minus published", delta)
    np.testing.assert_allclose(delta, 0, atol=1e-13)
