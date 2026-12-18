# Kepler-47 pack v1

[Load manifest](pack.json) · [Model](model/model.json) at `94aef472ba3c5a3a8eba60b989f966159beaccc2` · [Validation](validation/README.md) · [Runtime files](../../public/static/kernels/kepler-47/)

Load in order under `public/static/kernels/`. SHA-256 covers the uncompressed files.

| Path                    |   Bytes | SHA-256                                                            |
| ----------------------- | ------: | ------------------------------------------------------------------ |
| naif/lsk/naif0012.tls   |    5257 | `678e32bdb5a744117a467cd9601cd6b373f0e9bc9bbde1371d5eee39600a039b` |
| kepler-47/kepler-47.tf  |     824 | `e73364f881f85220c24e0c1583ec8fc33a6b2bac44a9c0feaf28060724c8ce70` |
| kepler-47/kepler-47.bsp | 1130496 | `6caae3f3bbaa2ced310c36ce3ba0d48e99fdb4b3befa96673a5115dccfd403d1` |

Use geometric NONE states in km and km/s relative to KEPLER-47 BARYCENTER (1500047000). The manifest assigns five project-local IDs ending 001–005 in A, B, b, d, c order. [NAIF ignores case](https://naif.jpl.nasa.gov/pub/naif/toolkit_docs/C/cspice/bodn2c_c.html), so the targets include STAR or PLANET. Frame KEPLER47_OROSZ (1500470) uses an identity TK transform relative to J2000 for bookkeeping only. This system has no geometric link to Sol and no body-fixed frames.

**Playback** is ET 295531266.18527824 through 421502467.1853311, inclusive. **SPK coverage** is ET 267840000 through 450316800 (2008-06-27 11:58:54.816 to 2014-04-09 11:58:52.814 UTC). The 2112-day interval accommodates whole records and more than a full 290-day guide on either side. The viewer also shifts sampling inside playback at the edges. The extra trajectory is padding.

## Interpolation and checks

The [generator](build/generate.py) fits first-kind Chebyshev nodes in each record to geometric barycentric positions, with velocity supplied by differentiating the type 2 polynomial. Use six-day degree-25 records for all five. This is the smallest tested layout passing **1 km and 0.01 m/s** for every body. All files are well below the [Pages 25 MiB per-file limit](https://developers.cloudflare.com/pages/platform/limits/).

| Days / degree | SPK bytes | Worst m | Worst mm/s |
| ------------- | --------: | ------: | ---------: |
| 2 / 18        |   2495488 |   0.126 |     0.0027 |
| 4 / 18        |   1250304 |   0.481 |      0.865 |
| 4 / 25        |   1693696 |   0.228 |     0.0041 |
| 6 / 25        |   1130496 |   0.633 |      1.064 |
| 8 / 25        |    848896 |  36.941 |     45.628 |

[CSPICE readback](validation/check_pack.py) checks 20,013 unique times per body including all record joins, their neighboring doubles and seconds, coverage edges, four jittered times each day (seed 47), both playback boundaries and all five endpoint guide windows. Compare against a fresh integration at the actual queried ET values. Separately read the [30 pre-build checkpoints](validation/epoch-checkpoints.csv). Check ID resolution, coverage, target roster and the six-dimensional frame transform.

| Body | Max m | Max mm/s | Frozen m | Frozen mm/s |
| ---- | ----: | -------: | -------: | ----------: |
| A    | 0.059 |   0.0073 |    0.048 |      0.0060 |
| B    | 0.166 |   0.0203 |    0.125 |      0.0166 |
| b    | 0.633 |    1.064 |    0.388 |       1.010 |
| d    | 0.069 |   0.0020 |    0.048 |      0.0005 |
| c    | 0.062 |   0.0014 |    0.044 |      0.0005 |

These are sampled packaging errors relative to the adopted trajectory. The [physical uncertainties](validation/README.md#between-events) are much larger.

## Clean offline build

From this directory on Python 3.12 with a C compiler. Install once with network access. No download is needed to build or check the pack after installation.

```sh
stage=$(mktemp -d)
python3.12 -m venv "$stage/venv"
. "$stage/venv/bin/activate"
python -m pip install -r validation/requirements.txt
python -m pip install --no-build-isolation -r validation/extension.txt
export PYTHONDONTWRITEBYTECODE=1
python validation/validate.py
python validation/sensitivity.py --jobs 4
python build/generate.py "$stage/a"
python build/generate.py "$stage/b"
diff -r "$stage/a" "$stage/b"
shasum -a 256 "$stage/a/"*
python validation/check_pack.py "$stage/a" ../../public/static/kernels/kepler-47
```

Two clean builds matched each other and Git on Apple silicon, Python 3.12.15. Floating-point and SPICE binary representations can vary by platform. Use readback tolerances for independent builds and the hashes above for deployed bytes. Pass `--days 8 --degree 25` and another empty directory to the builder to reproduce the rejected case. The checker exits nonzero for it. Viewer CI only consumes Git assets.
