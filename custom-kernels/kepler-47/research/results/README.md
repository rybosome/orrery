# Recreate the evidence

From `custom-kernels/kepler-47` with curl, Python 3.12, NumPy 2.2.6, SciPy 1.15.3 and Astropy 7.1.0, run in order. The first two commands populate an external cache on first use, verify every download and compare derived files with Git. Add `--write` to regenerate them.

```sh
cache=$(mktemp -d)
python research/analysis/extract.py "$cache"
python research/analysis/tess.py "$cache"
python research/analysis/check_solution.py
```

All `time`, `fit`, `conj_d` and eclipse dates are BJD minus 2455000 in days. Empty fields denote missing values. A and B are stars. In orbital order the planets are b, d, c.

- [states](states.csv) transposes Table 7 verbatim numerically, with mass in solar units, xyz in au, v in au/day. [jacobi](jacobi.csv) transposes Table 8. Semimajor axis in au, dimensionless eccentricity, angles in degrees including true anomaly f and mean anomaly M.
- [limits](limits.csv) gives Table 5 periods and conjunctions in days, eccentricity components, inclination and node, mass and size ratios, then Table 6 stellar masses and radii in solar units and planetary ones in Earth units. The binary node is fixed. The lower error on d's period lacks a minus sign in the journal. Retain it as printed and use its magnitude on the lower side in the sensitivity test.
- [rv](rv.csv) gives Table 1 raw and corrected velocities and uncertainties in km/s. [transits](transits.csv) gives Table 2 measured times with errors in minutes, durations with errors in hours, model dates, durations in hours, dimensionless impact and flags. [eclipses](eclipses.csv) gives Table 3 primary times before and after spot correction and secondary times with their separate errors in minutes. Use the integer row for both cycle counts. The fractional secondary label records the eclipse phase.
- [tess](tess.csv) gives an independent primary eclipse center, formal error in minutes, number of clean samples and fractional depth. Fit each ±0.18 d window around Eq. 1 with a symmetric trapezoid on a linear baseline, weighted by flux errors. The local covariance is scaled by reduced chi-square. Quality must be zero. Spot asymmetry, correlated noise and template error are outside that formal uncertainty. These eight fits use no trajectory predictions.
