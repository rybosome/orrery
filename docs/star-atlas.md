# Star atlas

Open **Star atlas** beside **Controls** in either scene. The compact chart starts with range rings. The expanded chart starts with a grid. Each remembers its own guides while the atlas is open. Switching sizes keeps the center, selection and scale across the shorter viewport dimension.

- Drag to pan. A vertical wheel or trackpad scroll always zooms. Horizontal wheel deltas are ignored. Pinch to zoom on a touch screen or trackpad.
- The orange mark leads to the other scene. Hover to see the route and its true distance. Click or tap in the atlas or the sky to open the same destination panel. Travel opens the destination's default scene and time. Browser Back returns to the previous URL.
- Select a reference star or labeled cluster to inspect its distance from the Sun. Select the shared neighborhood marker at larger scales to return to both systems.
- Arrow keys pan, `+` and `-` zoom, `0` fits both systems, `G` cycles guides, `F` changes size and `?` opens help. Tab reaches both system selectors. Escape backs out one level at a time.

## Reading distances

The atlas looks down from Galactic north, with the Galactic center up. Screen axes are Galactic −Y and −X, measured from the Sun in light-years. The grid origin is the current system. Rings follow the selected object. The scale bar, rings and grid measure projected distance.

[TRAPPIST-1](https://exoplanetarchive.ipac.caltech.edu/overview/TRAPPIST-1) is about 40.5 light-years away. Projecting its J2000 direction onto the disk gives a separation of about 22.3 light-years. The travel panel and hover line use the three-dimensional distance. The comparison at the widest view uses a nominal 100,000 light-year disk diameter.

The sky uses a distant direction independent of camera translation. From Sol we use TRAPPIST-1's J2000 right ascension and declination. From TRAPPIST-1 we use +Z, the [kernel frame's direction toward the observer](../custom-kernels/trappist-1/README.md). The scene's displayed body spheres can occult the marker. These are fixed directions, with no parallax or proper motion correction.

## What the map shows

The atlas loads its renderer and three local assets on first open. The two systems, route and guides work independently of the reference layers. Zooming blends nearby stars into clusters, then into a face-on illustration. The Sun is about 26,490 light-years from the Galactic center in this model. At large scales the two systems share a marker because their projected separation is too small to pick individually. Zoom stops where there is insufficient local coverage away from the Sun.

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
