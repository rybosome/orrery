# TRAPPIST-1 kernel pack v1

Use [pack.json](pack.json) for load order, target IDs, and frame names. The release realizes the [adopted Agol 2021 model](model/model.json) from Orrery commit `553d269f74f103c7f15c3b81fd9d07aea64a31a5`. Use geometric states (`NONE`) in km and km/s. Select `TRAPPIST-1 BARYCENTER` as the scene observer and `TRAPPIST1_AGOL` as its frame. Select the moving `TRAPPIST-1` host as the center for planetary orbit guides.

## Load order and coverage

Paths below resolve under [public/static/kernels](../../public/static/kernels/). The three new files total **5,127,459 bytes** and ship in ordinary Git.

| Order | Kernel                                                                           |     Bytes | SHA-256                                                            |
| ----- | -------------------------------------------------------------------------------- | --------: | ------------------------------------------------------------------ |
| 1     | [Shared UTC clock](../../public/static/kernels/naif/lsk/naif0012.tls)            |     5,257 | `678e32bdb5a744117a467cd9601cd6b373f0e9bc9bbde1371d5eee39600a039b` |
| 2     | [Names and frames](../../public/static/kernels/trappist-1/trappist-1.tf)         |     2,260 | `ec4aaa310adf50d8a125bc01184997e3113ab6861e63dc51027d87b4954da23e` |
| 3     | [Assumed planetary spins](../../public/static/kernels/trappist-1/trappist-1.tpc) |     1,103 | `629d38466e94dcc68cd0319eea6eadbb48ba61f74ec2eb70d72fc0d74a30a73e` |
| 4     | [Eight-body ephemeris](../../public/static/kernels/trappist-1/trappist-1.bsp)    | 5,124,096 | `c3a440c8efb82a66776947ef034963b951228f36198806165aa6a1bc9570fc9c` |

**Viewer playback** is 2015-09-18 00:00:00 through 2019-10-28 00:00:00 UTC, inclusive. **SPK coverage** is the entire 1,600-day reference integration, ET 493597251.8136 through 631837251.8136001 seconds past J2000, inclusive. This includes both the initial state and final reference checkpoint, with room around playback for orbit-guide sampling. The [playback validation](validation/README.md) quantifies the underlying model uncertainty.

The local barycenter has project ID 1500001000. The host and planets b–h have successive IDs 1500001001–1500001008. All eight segments reference this local barycenter directly. The pack supplies relative geometry within the system. There is no ephemeris connecting this origin to the Solar System. The frame kernel implements the local timing-fit axes as a constant identity rotation relative to J2000 for SPICE computation. The celestial position angle is unconstrained. Load this pack with its own declared dependencies.

Each planetary frame has local +Z along orbital north and local +X pointing from planet to star at the model epoch. The text PCK realizes the adopted uniform prograde rotation. The zero-obliquity poles and synchronous periods are appearance assumptions. The host has no body-fixed frame. [Planetary conventions](README.md) · [NAIF frame IDs and classes](https://naif.jpl.nasa.gov/pub/naif/toolkit_docs/C/req/frames.html) · [NAIF text PCK conventions](https://naif.jpl.nasa.gov/pub/naif/toolkit_docs/C/req/pck.html)

## Interpolation and readback

The [builder](build/generate.py) integrates the pinned eight-body model with IAS15 in source units. It samples positions at first-kind Chebyshev nodes and writes degree-25 type 2 SPK records. SPICE obtains velocity by differentiating the same position polynomial. The following errors compare CSPICE states with a fresh integration at 11,203 dates per body. The dates include four jittered samples per day, every day boundary, the adjacent seconds and both exact playback endpoints. The acceptance budgets are **1 km in position and 0.01 m/s in velocity**. These are sampled numerical errors against the nominal fit. The observations and joint posterior have separate uncertainties. [Readback script](validation/check_pack.py) · [NAIF type 2 writer](https://naif.jpl.nasa.gov/pub/naif/toolkit_docs/C/cspice/spkw02_c.html)

| Body | Record length (days) | Largest position difference (m) | Largest velocity difference (mm/s) |
| ---- | -------------------: | ------------------------------: | ---------------------------------: |
| Star |                    4 |                           1.001 |                              1.795 |
| b    |                    1 |                           0.613 |                              2.649 |
| c    |                    1 |                           0.475 |                              2.939 |
| d    |                    1 |                           0.218 |                              0.063 |
| e    |                    2 |                           1.027 |                              2.818 |
| f    |                    2 |                           0.173 |                              0.443 |
| g    |                    2 |                           0.102 |                              0.103 |
| h    |                    4 |                           2.856 |                              3.181 |

Values in this table round upward. Of the tested 1-, 2-, and 4-day lengths, each body uses the longest record meeting both budgets. Uniform one-day records also passed and occupied 8,196,096 bytes. Uniform two-day records occupied 4,100,096 bytes and exceeded the velocity budget for b, c and d. Uniform four-day records occupied 2,052,096 bytes and exceeded it for b–g. To repeat a comparison, give the generator `--uniform-days 1`, `2`, or `4` and run the same readback on that staging directory.

Across the [40 previously committed state checkpoints](validation/epoch-checkpoints.csv), the largest discrepancies were 0.748 m and 2.726 mm/s (rounded upward). CSPICE also checks each segment's full coverage and independently computes the expected pole and prime meridian at the model epoch, quarter-turns and interior/boundary dates. The [Playwright smoke test](../../e2e/trappist-1-kernel-pack.spec.ts) loads the released bytes with Orrery's actual browser worker. It compares the 40 states, checks the host-relative guide samples at both ends of playback, and exercises all seven body-fixed transforms.

## Offline regeneration

From the repository root on a little-endian host, use Python 3.12 and the [pinned validation dependencies](validation/requirements.txt). The release was built with Python 3.12.14, NumPy 2.2.6, REBOUND 4.4.10 and SpiceyPy 6.0.3 (CSPICE N0067) on macOS arm64. Two clean builds on that setup produced byte-identical files. Floating-point differences across libraries and platforms can change coefficient bytes. Compare independently rebuilt trajectories against the numerical budgets as well.

```sh
system=custom-kernels/trappist-1
stage=$(mktemp -d)
python3.12 -m venv "$stage/venv"
py="$stage/venv/bin/python"
"$py" -m pip install -r "$system/validation/requirements.txt"
"$py" -B "$system/build/generate.py" "$stage/kernels"
"$py" -B "$system/validation/check_pack.py" "$stage/kernels"
diff -qr "$stage/kernels" public/static/kernels/trappist-1
```

To validate the committed release, omit the directory argument to `check_pack.py`. With the repository's JavaScript dependencies and Playwright Chromium installed, run `pnpm exec playwright test e2e/trappist-1-kernel-pack.spec.ts`. Normal CI exercises the committed pack through that test. Kernel generation and numerical integration are offline release operations.
