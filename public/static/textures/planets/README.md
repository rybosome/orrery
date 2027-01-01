# Planet texture credits

This directory contains runtime textures used by Orrery.

Older demo textures are **256×128** PNGs. Venus, Earth, Mars, the Moon, Jupiter, Saturn, Uranus, Neptune and TRAPPIST-1 b through g also use higher-resolution maps.

## Kepler-47 c · The Broken Collar

The [three maps](../../../../docs/planet-art/kepler-47c/README.md) come from [procedural weather](../../../../tools/planet-art/kepler-47c/README.md). The `kepler-47c-` JPEG stores the lower haze in sRGB. Both PNGs store linear coverage, brightness and crest height. Vite supplies 512-wide previews of the two global maps. Only nearby views request the inset centred on 12° E, 20° N.

## Kepler-47 d · The Bend

The [approved direction](../../../../docs/planet-art/kepler-47d/README.md) and [editable weather](../../../../tools/planet-art/kepler-47d/README.md) are original speculative artwork for Orrery. The three `kepler-47d-` files contain the sRGB lower deck, linear RGB data for coverage, brightness and crest height, and a linear survey of those same three fields at 14° E, 14° S. Vite makes 512-wide previews of the global pair. The survey loads only on approach.

## Jupiter · June 2019

The [approved weather](../../../../docs/planet-art/jupiter/README.md) uses a fixed Hubble OPAL rotation in the IAU_JUPITER frame. The [production tools](../../../../tools/planet-art/jupiter/README.md) derive six files under `jupiter-2019/`. Credit NASA, ESA, A. A. Simon, M. H. Wong, the OPAL team and STScI/MAST, [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).

- The preview pair is 256 × 128. Medium and full color have widths of 2048 and 4096. Multiply the sRGB-decoded linear values by 1.20.
- The optical files carry linear coverage, haze and convection. Medium and full both sample `medium/optics.jpg`.
- The 2048-square `full/wake.jpg` contains two 2:1 surveys. The upper half spans 40–88° E and 30–6° S. The lower half spans 48–60° E and 20–14° S. The shader blends the surveys into the global map in planetographic coordinates.
- The original `jupiter.png` remains available to older links and the preview test fixture.

## Saturn · August 2025

The [approved v06 system](../../../../docs/planet-art/saturn/README.md) uses three complete levels under `saturn-2025/`. [Rebuild the fields](../../../../tools/planet-art/saturn/README.md) from Hubble OPAL and Cassini ISS and UVIS data. See the [source credits](../../../../CREDITS.md).

- `color.jpg` uses sRGB with a 1.20 linear scale. Widths are 512, 2048 and 4096. North is at the top. Latitude follows the oblate normal.
- `optics.jpg` stores linear coverage, haze and convection at widths 256, 1024 and 2048.
- `rings.png` carries a packed angular table in linear data, 68 rows high and 256, 2048 or 8192 samples wide. Do not regenerate these with ordinary mipmaps.
- The original `saturn.png` and 4096-sample `saturn-ring-coverage.png` remain available to old links and regression tests. The coupled renderer reads the new triplets.

## Uranus · November 2022

The [v02 northern portrait](../../../../docs/planet-art/uranus/README.md) uses one linear data PNG per level under `uranus-2022/`. The preview is 256 × 128, medium 1024 × 512 and full 2048 × 1024. RGB stores latitude displacement, signed contrast and cloud density. The [rebuild instructions](../../../../tools/planet-art/uranus/README.md) include decoding and verification.

Sol and the body preview draw ten narrow rings directly in the [ring shader](../../../../src/scene/uranusRings.glsl). Two Voyager 2 stellar occultations guide the profile across Epsilon. The [ring checks](../../../../tools/planet-art/uranus/rings/README.md) cover the variable width and the response to light. No ring texture is requested.

Keep `uranus-ring-coverage.png` for the [original C22b transit](../../../../tools/planet-art/uranus/studio/views.json). The older `uranus.png` and `uranus-rings.png` remain available for legacy links.

## Neptune · August 1989

The [approved v01 portrait](../../../../docs/planet-art/neptune/README.md) places the Great Dark Spot at 90° E, 22° S. [Voyager 2 ISS exposures](https://pds-rings.seti.org/voyager/iss/calib_images.html) from 14 August guided the [procedural weather](../../../../tools/planet-art/neptune/README.md). Credit NASA/JPL-Caltech and NASA PDS Ring-Moon Systems Node.

Each level under `neptune-1989/` contains a pair of north-up, east-positive maps in planetographic latitude. Both maps have the same width at each level, 512 for preview, 2048 for medium and 4096 for full.

- `color.png` stores lower cloud variations. Decode sRGB to linear light, multiply by 0.68 and subtract 0.36 to recover the signed values.
- `optics.png` stores linear data. Multiply red by 2.5 to recover the high cloud signal. Green controls relative cloud height and blue controls haze.
- The original `neptune.png` remains available to older links.

## TRAPPIST-1 b · The Drowned Ring

Original speculative artwork for Orrery. A broken arc of copper-brown crust survives flooding by darker basalt. An earlier generation of impacts lies under the flows. Later impacts cut through them. The design assumes a rocky body with little atmospheric scattering. No resolved image establishes this geography or palette.

These 4096 × 2048 maps come from one spherical terrain model evaluated at 16384 × 8192. Orbital photography informed the design. The maps contain no imagery from those photographs or the concept illustrations.

- `trappist-1b-albedo-4k.jpg` contains unlit sRGB color. Apply a white tint.
- `trappist-1b-normal-4k.jpg` contains linear, east/north/outward OpenGL normals from the elevation gradients. Use `normalScale: 1.7`.
- `trappist-1b-roughness-4k.png` contains linear grayscale roughness. Use a multiplier of 1.

The reference camera faces 90°W in the source atlas. The scene rotates the map 37° east to put that view at 53°W in the synchronous spin frame. This leaves the landmark on the day side with the star to its right.

## TRAPPIST-1 c · The Crossing

[The Crossing](../../../../docs/planet-art/trappist-1c/README.md) is an imagined rocky surface. Two dark ridges rise through pale, impact-fragmented rock. One cuts across the rim of an older crater. The [production tools](../../../../tools/planet-art/trappist-1c/README.md) derive all three 4096 × 2048 maps from the same 16384 × 8192 terrain. The illustrations and orbital photographs served only as visual references.

- `trappist-1c-albedo-4k.jpg` contains unlit sRGB color. Apply a white tint.
- `trappist-1c-normal-4k.jpg` contains linear OpenGL tangent normals. Use `normalScale: 1.75`.
- `trappist-1c-roughness-4k.png` contains linear grayscale roughness. Use a multiplier of 1.

Rotate the atlas 51° east to put its reference meridian at 39°W. Keep high-detail sampling enabled on both b and c. The 4K set for c totals 16.35 MB. It preserves the gap between the ridges at ordinary viewing distances and works with the startup mip generator.

## TRAPPIST-1 d · The Cleft

[The Cleft](../../../../docs/planet-art/trappist-1d/README.md) depicts an imagined volcanic plain winding around stranded crust. A small impact deposit gives the northern opening a trace of bronze. The [production tools](../../../../tools/planet-art/trappist-1d/README.md) generate color, normals and roughness from the same 16384 × 8192 terrain. No concept illustration or spacecraft photograph supplies texture pixels.

- `trappist-1d-albedo-4k.jpg` contains unlit sRGB color. Use white for neutral inspection and a `#c6e2ff` tint in the warm scene.
- `trappist-1d-normal-4k.jpg` contains linear OpenGL tangent normals. Use `normalScale: 1.6`.
- `trappist-1d-roughness-4k.png` contains linear grayscale roughness. Use a multiplier of 1.

The high-detail 4096 × 2048 set totals 14.23 MB. Rotate the atlas 43.876° east to place the 90°W reference meridian at 46.124°W in the body frame.

## TRAPPIST-1 e · The Breakwater

[The Breakwater](../../../../docs/planet-art/trappist-1e/README.md) imagines an ocean and two cloud layers on a synchronously rotating world. The [generator](../../../../tools/planet-art/trappist-1e/README.md) uses body-fixed east longitude and north up. Only albedo uses sRGB.

| Files after `trappist-1e-`          | Global width | Strait survey | Contents                                                            |
| ----------------------------------- | -----------: | ------------: | ------------------------------------------------------------------- |
| albedo.jpg · normal.jpg · water.png |         4096 |          2048 | Unlit color, east/north/outward tangent normals and liquid coverage |
| roughness.png                       |         2048 |             — | Linear roughness                                                    |
| high.png · low.png                  |         4096 |          2048 | Linear opacity, normalized top height and optical body              |
| high-normal.jpg                     |         4096 |          2048 | Upper cloud normals                                                 |
| low-normal.jpg                      |         2048 |             — | Lower cloud normals                                                 |

The eight global fields load as a single 512 × 256 preview group and refine together at focus. Six additional files with the `strait-` prefix form a square gnomonic survey centered at 44.85°W, 8.7°S. The survey covers 3,050 km across the tangent plane. The shader intersects two cloud layers along the star and camera rays. Ice has no liquid reflection.

## TRAPPIST-1 f · The Offset

[The Offset](../../../../docs/planet-art/trappist-1f/README.md) imagines a frozen ocean. The [generator](../../../../tools/planet-art/trappist-1f/README.md) exports three global maps in body-fixed east longitude with north up. All three get a 512 × 256 preview. Filter the color in linear light and preserve the material channels as linear data.

| File after `trappist-1f-` | Size        | Contents                                        |
| ------------------------- | ----------- | ----------------------------------------------- |
| `albedo-4k.jpg`           | 4096 × 2048 | Unlit sRGB ice, refrozen seams and exposed rock |
| `normal-2k.jpg`           | 2048 × 1024 | Tangent normal in east, north and outward order |
| `roughness-2k.png`        | 2048 × 1024 | Smoother young ice and rougher crushed margins  |

## TRAPPIST-1 g · The Comb

[The Comb](../../../../docs/planet-art/trappist-1g/README.md) shows glaciers flowing between exposed ridges. The [generator](../../../../tools/planet-art/trappist-1g/README.md) places all three global maps in body-fixed east longitude with north up. Give each map a 512 × 256 startup preview. Filter the color in linear light and keep normals and roughness linear. The scene uses normal strength 2.

| File after `trappist-1g-` | Size        | Contents                                        |
| ------------------------- | ----------- | ----------------------------------------------- |
| `albedo-4k.jpg`           | 4096 × 2048 | Unlit sRGB snow, ice, debris and dark rock      |
| `normal-2k.jpg`           | 2048 × 1024 | Tangent normal in east, north and outward order |
| `roughness-2k.png`        | 2048 × 1024 | Smoother ice and rougher mountain slopes        |

## TRAPPIST-1 h · The Missing Rim

[The Missing Rim](../../../../docs/planet-art/trappist-1h/README.md) shows an impact cutting through an older basin. Three groups of frost pockets lie under the western wall. The [generator](../../../../tools/planet-art/trappist-1h/README.md) uses physical east longitudes with north up. All three maps start with 512 × 256 previews. Filter color in linear light and treat the other two maps as linear data. The scene uses normal strength 1.75.

| File after `trappist-1h-` | Size        | Contents                                        |
| ------------------------- | ----------- | ----------------------------------------------- |
| `albedo-4k.jpg`           | 4096 × 2048 | Unlit sRGB rock and frost                       |
| `normal-2k.jpg`           | 2048 × 1024 | Tangent normal in east, north and outward order |
| `roughness-2k.jpg`        | 2048 × 1024 | Smoother deposits and rougher exposed rock      |

## Per-file sources

See the [generated image credits](../../../../CREDITS.md) for sources, rights policies and processing details. Follow the [registration guide](../../../../assets/README.md) when replacing a map.

### Venus

Sol uses the [two linear Venus fields](venus/) at 512 × 256 and 4096 × 2048. The weather PNG stores wide-range RGB divided by 1.6. The optics channels encode upper cover, softened occlusion and the deeper level, scaled by 0.8 with a 0.5 bias. Both maps begin at 0° east, wrap at 360° and put north at the top. Keep the legacy radar texture separate from visible cloud work. See the [rebuild and credits](../../../../tools/planet-art/venus/fields/README.md).
