# Star atlas

Expand **Controls** in any scene. **Atlas** is the first tab. Sol and TRAPPIST-1 open on a 55 light-year field centered on home. Kepler-47 opens on a 5,000 light-year field with the binary and the Solar neighborhood in view. Use the guide selector to switch between rings, a grid and no guides. Expanding the chart preserves the guides, center, selection and scale across the shorter viewport dimension. Switching tabs or closing the controls preserves the guide setting and resets the view when you reopen the atlas.

- Drag to pan. A vertical wheel or trackpad scroll always zooms. Horizontal wheel deltas are ignored. Pinch to zoom on a touch screen or trackpad. Hover over or tap the magnifier to reveal the zoom buttons and the target that recenters the map.
- Zoom out to find Kepler-47 from Sol or TRAPPIST-1. Hover over an orange mark to preview a trip. Select a system on the map or its orange diamond in the sky to open the same card.
- Choose **Travel** to open another system’s default scene and time. Browser Back returns to the previous URL.
- The TRAPPIST-1 and Kepler-47 cards also offer **System survey**, even for your current system. Start with **Overview** or open **Field guide** for a single world. Closing the survey returns you to the card.
- From Kepler-47, Sol and TRAPPIST-1 appear about 0.65° apart in the sky. When their diamonds would overlap, Orrery spaces them apart so you can select either one. Thin lines point to their true positions. A foreground body can hide either destination independently.
- Select a reference star or labeled cluster to inspect its distance from the Sun. At large scales, select **All systems** to see the two regions, then the shared Solar neighborhood marker to separate Sol and TRAPPIST-1.
- Arrow keys pan, `+` and `-` zoom, `0` recenters the map on the current system, `G` cycles guides, `F` changes size and `?` opens help. Escape backs out one level at a time.

![From Kepler-47, the two diamonds point back to the positions of TRAPPIST-1 and Sol. The TRAPPIST-1 card offers System survey and travel.](sky-beacons.png)

## Reading distances

The atlas looks down from Galactic north, with the Galactic center up. Screen axes are Galactic −Y and −X, measured from the Sun in light-years. The rings and grid both use the current system as their origin, even when you select another object. The scale bar, rings and grid measure projected distance.

The route between Sol and [TRAPPIST-1](https://exoplanetarchive.ipac.caltech.edu/overview/TRAPPIST-1) shows two distances. **Map** gives the projected distance in the Galactic plane, about 22.3 light-years. That puts the destination just beyond the 20 light-year ring. **3D** includes the difference in height perpendicular to the plane, giving the full 40.5 light-years shown on the system card.

| Systems                  | Map (ly) | 3D (ly) |
| ------------------------ | -------: | ------: |
| Sol and TRAPPIST-1       |     22.3 |    40.5 |
| Sol and Kepler-47        |    3,274 |   3,343 |
| TRAPPIST-1 and Kepler-47 |    3,252 |   3,329 |

We take the position of [Kepler-47](https://exoplanetarchive.ipac.caltech.edu/overview/Kepler-47) from the NASA Exoplanet Archive’s `pscomppars` table (RA 295.2978883°, Dec 46.9204303°, distance 1,025.02 pc). Distances are rounded for display. The distance estimate for Kepler-47 alone has an uncertainty of about 100 light-years.

We subtract positions in equatorial coordinates to find each direction in the sky. Sol uses J2000. In the local frames of [TRAPPIST-1](../custom-kernels/trappist-1/README.md) and [Kepler-47](../custom-kernels/kepler-47/README.md), +Z points back toward Sol. The transit models leave the orientation around that line of sight free. For the illustration, projected Galactic north lies 40° from +Y toward +X at TRAPPIST-1 and −56° at Kepler-47. The Milky Way and the markers use the same rotation. These are fixed directions, independent of camera translation, without parallax or proper motion corrections.

## What the map shows

The atlas loads its renderer and three local assets on first open. The three systems, routes and guides work independently of the reference layers. Zooming blends nearby stars into clusters, then into a face-on illustration. The Sun is about 26,490 light-years from the Galactic center in this model. Zoom stops where there is insufficient local coverage away from the Sun.

Star brightness, the smoothed cluster light, arm labels and the alignment of the illustration are approximate. Survey coverage is uneven. A sparse area can simply mean that fewer objects were cataloged or retained there.

### Sources and adaptations

- `stars.bin` contains a filtered and reprojected sample of 12,895 stars from [HYG 4.1 by David Nash](https://github.com/astronexus/HYG-Database/blob/main/hyg/README.md). The adapted data retains the [CC BY-SA 4.0 license](https://creativecommons.org/licenses/by-sa/4.0/). We use primary entries within 1,750 light-years, retain named stars and thin the faint or off-plane background.
- `clusters.bin` contains 6,805 projected cluster positions from [Hunt & Reffert (2023), Table 3](https://doi.org/10.26093/cds/vizier/bc-n1/lbbe), via CDS VizieR, based on Gaia DR3. We approximate the Sun's Galactocentric position as (−8,122, 0, 20.8) pc, filter by distance and height, and use member counts for display weights. See the [catalog and column descriptions](https://cdsarc.cds.unistra.fr/viz-bin/cat/J/A+A/673/A114).
- `milky-way.jpg` is a green, edge-feathered adaptation of [The best Milky Way map, by Gaia](https://www.esa.int/media/the-best-milky-way-map-by-gaia) © ESA/Gaia/DPAC, Stefan Payne-Wardenaar (2025). Original and adaptation are licensed under [CC BY-SA 3.0 IGO](https://creativecommons.org/licenses/by-sa/3.0/igo/). The illustration spans roughly 130,000 light-years across its square.

### Regeneration

The binary layers are independent gzip-compressed JSON arrays. Each row holds projected x and y, three-dimensional distance, magnitude or member count, display name, and an optional proper-name flag. The browser never contacts a catalog service. To rebuild from the repository root with Python 3.10+ and the installed Node dependencies, keep the source downloads in a temporary directory.

```sh
inputs=$(mktemp -d)
curl -fsSL 'https://raw.githubusercontent.com/astronexus/HYG-Database/main/hyg/CURRENT/hygdata_v41.csv' -o "$inputs/hyg.csv"
curl -fsSLG 'https://vizier.cfa.harvard.edu/viz-bin/asu-tsv' \
  --data-urlencode '-source=J/A+A/673/A114/clusters' \
  --data-urlencode '-out=Name,X,Y,Z,N' \
  --data-urlencode '-out.max=10000' -o "$inputs/clusters.tsv"
curl -fsSL 'https://media.esa.int/legacy/web/images/esa_multimedia/images/2025/01/the_best_milky_way_map_by_gaia/26530987-1-eng-GB/The_best_Milky_Way_map_by_Gaia.jpg?dl' -o "$inputs/gaia.jpg"
python3 scripts/atlas-catalog.py "$inputs/hyg.csv" "$inputs/clusters.tsv"
node scripts/atlas-galaxy.mjs "$inputs/gaia.jpg"
pnpm assets:register public/static/atlas/milky-way.jpg
pnpm assets:credits
pnpm assets:check
```
