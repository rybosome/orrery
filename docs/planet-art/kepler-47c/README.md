# Kepler-47 c · The Broken Collar

[System briefs](../kepler-47.md) · [Desktop and phone links](../../../custom-kernels/kepler-47/README.md) · [Rebuild and verify](../../../tools/planet-art/kepler-47c/README.md) · [Four approvals](approved/record.json)

The northern shelf trails into three pearl tips. A shorter, thinner sheet starts farther east and closer to the equator. The strongest indigo sits between them. From a distance the two shelves should still read as one interrupted collar above a quiet southern hemisphere.

![C1b, neutral Cycles and the daylight viewer at equal disk diameter](benchmark.jpg)

C1b sets the silhouette and color. The comparison places all three disks at 378 pixels across. The Cycles study uses a neutral key at 48°. Orrery uses the saved 45° phase and its normal warm light and postprocessing. No color correction was applied to these frames. The viewer lifts the darks and softens the fainter shelf.

## Passing through the gap

![Approved overhead and two low studies alongside matching Cycles and Orrery stations](passage.jpg)

H1 sets the uninterrupted lane. L1 guides the curls on the higher lip and L2 the thin southern veil. The low studies are independent illustrations. In the shared spherical model the horizon curves more, the opening appears broader and the tips cast shorter shadows. There is no added atmospheric glow. The far side has a loose, southward fan that crosses the longitude seam.

The [guides](../../../tools/planet-art/kepler-47c/weather.h) control width, offset, drift and taper. Broad eddies carry both the pigment and the shelf boundaries. Smaller rotations turn the northern lip back on itself, then shear pulls thin filaments off its edge. The lower layer stays visible where the two ends pass. Maximum upper cover on the 20° N traverse from 4° to 20° E was 22/255 in the global master and 21/255 in the inset. The indigo remains under reverse lighting because it is lower-cloud color. Illumination and shadow move independently of the pigment.

The first render had a blunt point. Splitting it and increasing shear gave too many stripes across the gap. The final version reduces contrast in the shelf cores and suppresses detached strands in the opening. In Cycles the haze sits 65 km below the nominal radius, with up to 45 km of displacement on the upper shell. A 195 km control exaggerates the separation and gives a wider dark edge at grazing angles. The smaller setting keeps both sheets close to the haze. Cloud composition, relief, spin and weather are illustrative. See the [science notes and spacecraft references](../kepler-47.md#c).

## Camera and light

The route still opens at b on 13 May 2011 at 00:00 UTC, ET 358516866.2. In the [kernel pack](../../../custom-kernels/kepler-47/pack.json) frame the vector from c to A is about (37,790,362, −1,201,547, 133,957,304) km. A spans 0.536° and B spans 0.190° at 4.775° separation. A lights all three planets with intensity 2.5 and ambient fill 0.12. B remains emissive. The studio uses the same key direction for the saved views and an angular light source. The viewer uses its existing point light.

The [scene](../../../src/scenes/kepler47.ts) projects the daylight eye onto the equator perpendicular to orbital north for longitude zero at arrival. The planet rotates prograde once every 18 hours, computed from the absolute ephemeris time. The weather co-rotates unchanged. No scientific rotation model, camera default, radius, timeline, kernel or guide changes.

| View                    | Diameter or distance from center | Approximate km per pixel |
| ----------------------- | -------------------------------- | -----------------------: |
| Distant                 | 150 px                           |      395 across diameter |
| Desktop, 1440 × 900     | 658 px                           |             64 at center |
| Narrow, 390 × 844       | 280 px                           |            181 at center |
| Approach                | 1.89 radii                       |             28 at center |
| Overhead                | 1.45 radii                       |             14 at center |
| Passage detail          | 1.16 radii                       |            5.1 at center |
| Global master / runtime | 8192 / 2048 wide                 |    22.75 / 91 on equator |
| Survey master / runtime | 4096 / 2048 across 32°           |  4.04 / 8.09 north–south |

The radius is 29,658.165 km. For a center ray at nadir use twice the altitude times the tangent of half the vertical field, divided by canvas height. Oblique views at 1.29 radii spread that footprint toward the horizon. The inset spans 4° W to 28° E, 12° to 28° N. Its optical fields blend out between 39% and 49% of its full extent measured from the center on each axis.

## What the viewer loads

The original uniform lilac material remains the fallback. The [shader](../../../src/scene/cloudVeil.glsl) samples lower color along the sight line and traces toward A for shadow. It approximates relief with a perturbed normal on the true-size picking sphere. Cycles uses separate displaced geometry. The shader now projects slopes onto the smooth tangent plane to remove a visible grid near the terminator. This also smooths d without changing its maps or palette. Against the earlier d capture the mean absolute difference was 0.38 levels per channel over the central 624 × 624 square. On b it was below 0.001.

| Files for c                   | Encoded bytes | Estimated RGBA8 with mipmaps |
| ----------------------------- | ------------: | ---------------------------: |
| Two startup PNGs at 512 × 256 |       275,455 |                     1.33 MiB |
| Selected pair at 2048 × 1024  |     1,693,887 |                    21.33 MiB |
| Alternate pair at 4096 × 2048 |     5,616,086 |                    85.33 MiB |
| Common survey at 2048 × 1024  |     1,874,784 |                    10.67 MiB |

Cold arrival fetched only the previews for c, 276,055 bytes with local HTTP overhead. Daylight focus fetched an additional 1,694,487 bytes. The survey transferred 1,875,084 bytes on approach. It enters at 1152 focused pixels and releases below 864, with low-memory mode suppressing the survey. Retaining previews gives an estimated 33.33 MiB for c at closest approach versus 97.33 MiB with the alternate pair. This excludes CPU copies, other planets, driver overhead and transient uploads.

Two Vite production builds used the same inset. Mean absolute 8-bit RGB differences between the pairs were 0.16 at distance, 0.36 at desktop daylight, 0.49 on approach and 0.43 at passage detail, using centered circles of radius 70, 324, 425 and 423 pixels respectively. The larger pair resolves some extra fringe beyond the inset. The 2048 pair saves 64 MiB and preserves the full-disk silhouette.

## Checks

- Both clean bakes agreed on raw data, masters, candidates and survey. Six decoded Cycles frames matched after opening the packed project in a fresh process without external maps. Across all four survey margins the largest mean absolute channel difference was 4.87 levels or less. The seam was below 0.54 and the polar rows were constant.
- Inspected each deck alone, both heights, quarter, crescent, reverse light, far side, poles, seam and four survey edges. Tested the normal viewer on desktop and a narrow Chromium viewport. The disk matched on reload, after stepping in both directions and after a delayed texture finished. A focus round trip through star B preserved the epoch. Forward and reverse playback moved through it.
- With a missing startup, detail or survey file the viewer respectively retained the lit fallback, both previews or the global pair. The [capture script](../../../tools/planet-art/kepler-47c/capture.mjs) saves the URLs, resource timings and comparisons for local inspection.
