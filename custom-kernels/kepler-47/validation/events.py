"""Search apparent conjunctions from dynamics alone. No catalog event seeds."""

from dataclasses import dataclass

import numpy as np
from scipy.interpolate import make_interp_spline
from scipy.optimize import brentq

from dynamics import C, R, NAMES, track


@dataclass
class Event:
    front: str
    back: str
    time: float
    impact: float
    hours: float


class Survey:
    def __init__(self, start=-35.49, end=1424.0, steps=32, **options):
        self.grid = np.linspace(start, end, int(np.ceil((end - start) * steps)) + 1)
        times = np.arange(np.floor(start) - 1, np.ceil(end) + 1 + 1 / steps, 1 / steps)
        states = track(times, **options)
        self.daily = states[::steps]
        self.orbits = [
            make_interp_spline(times, states[:, i, :], k=7) for i in range(5)
        ]

    def apparent(self, i, t):
        orbit = self.orbits[i]
        emission = t
        for _ in range(4):
            emission = t + orbit(emission)[..., 2] / C
        state = orbit(emission)
        # Derivative w.r.t. arrival time. Preserve physical vz for spectroscopy.
        state[..., 3:5] /= 1 - state[..., 5:6] / C
        return state

    @staticmethod
    def slope(delta):
        return (delta[..., :2] * delta[..., 3:5]).sum(axis=-1)

    def events(self):
        samples = [self.apparent(i, self.grid) for i in range(5)]
        for i, j in [(1, 0), *[(p, s) for p in range(2, 5) for s in range(2)]]:

            def relative(t):
                return self.apparent(i, t) - self.apparent(j, t)

            slopes = self.slope(samples[i] - samples[j])
            for k in np.where((slopes[:-1] < 0) & (slopes[1:] >= 0))[0]:
                t = brentq(lambda x: self.slope(relative(x)), *self.grid[k : k + 2])
                delta = relative(t)
                if i >= 2 and delta[2] <= 0:
                    continue
                front, back = (i, j) if delta[2] > 0 else (j, i)
                distance = np.linalg.norm(delta[:2])
                if distance >= R[i] + R[j]:
                    continue

                def duration(radius):
                    if distance >= radius:
                        return np.nan

                    def limb(x):
                        return np.linalg.norm(relative(x)[:2]) - radius

                    contacts = []
                    for sign in (-1, 1):
                        edge = t
                        while limb(edge) < 0:
                            edge += sign / 96
                            assert abs(t - edge) < 1
                        contacts.append(brentq(limb, *sorted((edge, t))))
                    return (contacts[1] - contacts[0]) * 24

                yield Event(
                    NAMES[front],
                    NAMES[back],
                    t,
                    distance / R[back],
                    duration(R[i] + R[j]),
                )
