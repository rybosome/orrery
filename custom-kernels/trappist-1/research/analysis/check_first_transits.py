"""Short independent Newtonian check of the first conjunction of each planet.

Uses only the published epoch snapshot. No SPICE, fit, posterior or long-arc
output. Run with python3 -B to keep the research directory free of bytecode.
"""

import math

from check_solution import EPOCH, G, PLANETS, events_by_planet, read_table


def accelerations(x, z, mass):
    ax, az = [0.0] * 8, [0.0] * 8
    for i in range(8):
        for j in range(i):
            dx, dz = x[j] - x[i], z[j] - z[i]
            inverse_cube = G / (dx * dx + dz * dz)**1.5
            fx, fz = dx * inverse_cube, dz * inverse_cube
            ax[i] += mass[j] * fx
            az[i] += mass[j] * fz
            ax[j] -= mass[i] * fx
            az[j] -= mass[i] * fz
    return ax, az


def first_events(snapshot, mass, step):
    x, _, z, vx, _, vz = [axis.copy() for axis in snapshot]
    ax, az = accelerations(x, z, mass)
    found = {}
    for n in range(math.ceil(20 / step)):
        # Velocity Verlet, with a linear root between the two sky crossings.
        old = [coord - x[0] for coord in x]
        for i in range(8):
            vx[i] += 0.5 * step * ax[i]
            vz[i] += 0.5 * step * az[i]
            x[i] += step * vx[i]
            z[i] += step * vz[i]
        ax, az = accelerations(x, z, mass)
        for i in range(8):
            vx[i] += 0.5 * step * ax[i]
            vz[i] += 0.5 * step * az[i]
        for i, planet in enumerate(PLANETS, 1):
            new = x[i] - x[0]
            if planet not in found and old[i] * new <= 0 and z[i] > z[0]:
                fraction = old[i] / (old[i] - new)
                found[planet] = EPOCH + (n + fraction) * step
        if len(found) == len(PLANETS):
            return found
    raise ValueError("Missing a near-side crossing in the first 20 days")


def main():
    snapshot = [list(map(float, row)) for row in read_table("T1_maxlike_xv.txt")]
    mass = [float(row[0]) for row in read_table("elements_noprior_students.txt", ",")]
    published = events_by_planet(read_table("T1_maxlike_tt.txt"), 2)
    runs = [first_events(snapshot, mass, step) for step in (0.002, 0.001, 0.0005)]
    print("planet reference_d extrapolated_minus_reference_s refinement_change_s")
    for planet in PLANETS:
        coarse, medium, fine = (run[planet] for run in runs)
        # Cancel the leading step-squared error. Compare successive refinements.
        a = medium + (medium - coarse) / 3
        b = fine + (fine - medium) / 3
        index, reference, _ = published[planet][0]
        residual = (b - reference) * 86400
        change = (b - a) * 86400
        print(f"{planet} {reference:.10f} {residual:+.6f} {change:+.6f}")
        assert index == 1
        assert abs(change) < 0.01 and abs(residual) < 1, planet


if __name__ == "__main__":
    main()
