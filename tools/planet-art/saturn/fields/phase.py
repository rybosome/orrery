"""Estimate longitudinal motion of OPAL structures over one turn."""

import numpy as np
from scipy.ndimage import gaussian_filter, gaussian_filter1d


def clean(a):
    # Suppress slowly varying limb and mosaic offsets.
    med = np.median(a, axis=1)
    z = a - med[:, None]
    c = np.clip(z, -0.036, 0.036)
    flat = c - gaussian_filter(c, (9, 7), mode=("nearest", "wrap"))
    return gaussian_filter(flat, (0.82, 1.2), mode=("nearest", "wrap"))


def correlate(a, b):
    def ff(u):
        return np.fft.rfft(u / norm(u), axis=1)

    def norm(u):
        return np.maximum(1e-6, np.linalg.norm(u, axis=1))[:, None]

    return np.fft.irfft(ff(a).conj() * ff(b), axis=1)


def measure(raw):
    bands = ("f502n", "f631n", "f763m")
    cleaned = {
        k: clean(raw[k]) for k in (epoch + b for epoch in ("2025a_", "2025b_") for b in bands)
    }
    cc = np.stack([correlate(cleaned["2025a_" + b], cleaned["2025b_" + b]) for b in bands])
    c = gaussian_filter1d(cc.mean(0), 2.0, axis=0)
    win = np.arange(-28, 97)
    best = win[c[:, win].argmax(axis=1)]
    corr = c[np.arange(900), best]
    return cleaned, best, corr
