# TRAPPIST-1 c · The Crossing

[Approved globe](approved/mixed.png) · [Regional study](approved/crossing-study.png) · [Orrery scene](../../trappist-1c.png) · [Rebuild and edit](../../../tools/planet-art/trappist-1c/README.md) · [All seven briefs](../trappist-1.md)

![The approved mixed globe, the displaced Cycles render and the 4K material in Orrery’s neutral preview](benchmark.jpg)

## What to preserve

At a distance, find the gap in the diagonal. A pale plain extends through it from a warm western hollow into the northern and southeastern basins. Just below center, a faint crescent is all that survives of an enormous crater wall. Its northeastern end disappears under a younger ridge. Look closer and a sharp little crater interrupts the ridge itself.

The **Bleached Desert** brief produced three studies. **The Pale Lowlands** supplied the connected plains and **The Broken Steps** supplied the staggered ridges. **The Long Throw**, an asymmetric spray from a glancing impact, remains unassigned. Moving the steps to the tip of the headland or the southern edge left the center open. Bringing them across the plains in two separated stretches gave c its distinctive shape.

The approved globe is **The Crossing, original Mixed**. It keeps warm buff rock on the west and the shallow crater floor, ivory in the northern and southeastern interiors and muted ochre among older, grayer outcrops. A later ivory study reduced the differences between those areas.

For a new study, frame the disk north up against black with the light from the right. Start the first ridge in the cratered upland at ten o’clock and let it die out well before center. Bring the second ridge down from the northeastern headland, over the old rim and toward four o’clock, where it breaks into shorter steps. Keep the limb sharp and the rocks matte, with no visible clouds or haze.

Both PNGs are original AI-generated illustrations. The globe governs geography and color. The independent regional study guides the relationship between the broken rim, the shelf above it and the apron of debris below. Its viewing angle and individual craters differ from the model. Neither illustration enters the terrain or material calculation.

## From observations to an imagined surface

The [system model](../../../custom-kernels/trappist-1/README.md) adopts a 6,995 km radius from [Agol et al.](https://doi.org/10.3847/PSJ/abd022). The [JWST eclipse](https://doi.org/10.1038/s41586-023-06232-z) and [15 μm phase curve](https://doi.org/10.1038/s41550-026-02806-9) disfavor a thick atmosphere that redistributes heat efficiently. The phase curve permits a bare surface more reflective than b’s, or a thin atmosphere. The visible colors, minerals and landforms remain unknown.

For the exposed-rock interpretation, [laboratory measurements of powdered igneous rock](https://doi.org/10.1016/j.icarus.2026.117079) suggest a way to brighten the surface. Impacts crush silicates and scatter the powder across darker bedrock. This gives c a desert palette without assuming dunes, wind or past water.

| Photographic reference                                                                                                                                                                                                   | What to look for                                                                                                       |
| ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ | ---------------------------------------------------------------------------------------------------------------------- |
| [Galileo, Moon](https://science.nasa.gov/photojournal/moon-color-composite/) and [LROC, Orientale](https://science.nasa.gov/photojournal/orientale-basin/)                                                               | Large regions remain legible across the disk. Up close, islands of old rim stand above smoother material.              |
| [MESSENGER, Mercury](https://science.nasa.gov/photojournal/messenger-reveals-mercurys-geological-history/)                                                                                                               | A scarp crosses an older crater in a field about 500 km wide, the width of the Junction view.                          |
| [MESSENGER, ghost craters](https://science.nasa.gov/photojournal/lava-plains-and-ghost-craters/)                                                                                                                         | Look for the faintest trace that still reads as a rim. On Mercury the likely cover is lava.                            |
| [HiRISE, Arabia Terra](https://science.nasa.gov/photojournal/stepping-it-up-in-arabia-terra/) and [ISS, Bolivian salt flats](https://science.nasa.gov/earth/earth-observatory/salt-flats-mountains-and-moisture-144826/) | Look at broken ledges and sharp changes in brightness. Avoid a continuous bright shoreline that suggests a dried lake. |

## Building the sequence

1. **Burial.** [Geography](../../../tools/planet-art/trappist-1c/geography.hpp) defines 113 editable paths on the sphere. The [terrain generator](../../../tools/planet-art/trappist-1c/terrain.cpp) compares a cratered substrate with the depth of the deposits. Pale rubble and impact melt fill lows. Exposed blocks interrupt thinner cover. On the far side, long north–south scarps cross smaller pale patches around a dark southern interior.
2. **Compression.** The [fault model](../../../tools/planet-art/trappist-1c/folds.hpp) raises overlapping slabs as the crust shortens. A low arc of the older impact survives south of the central thrust. Its wall breaks into displaced remnants where the two meet.
3. **Excavation and collapse.** [Younger impacts](../../../tools/planet-art/trappist-1c/impacts.hpp) cut both the old crust and the steps. A roughly 21 km crater straddles the new front. [Fragments and small secondary craters](../../../tools/planet-art/trappist-1c/fragments.hpp) interrupt the apron. [Slope relaxation](../../../tools/planet-art/trappist-1c/relax.hpp) moves loose debris downhill while allowing fresh rock faces to stay steeper.

## What changed under inspection

![Independent regional study, the first two Cycles tests and the final view of the impact cutting the step](junction.jpg)

In pass 01 an outcrop on the right overwhelms the crossing. Pass 02 pulls it back but leaves two narrow parallel lines. The final version varies the height and spacing of individual ledges, breaks the old rim into shorter arcs and leaves a quieter plain below. The three Cycles views share a 500 km field. The light angle from the local vertical changed from 68° to 55° to 51°, so compare the shapes as well as their shadows.

The 16K globe resolves about 2.68 km per sample at the equator. Two 4K surveys cover the western ridge and the central step at 635 m and 317 m spacing. The 175 km close-up still looked soft at full size. Nesting a third 4K survey at 73 m spacing resolved the young crater’s rim. The first attempt exaggerated the radial grooves. Lowering their relief kept the broken apron visible in low light.

## Reviewing a rebuild

- Match the globe at 39° phase from 4.3 radii with a 91% disk and light from the right. Cycles uses a 4.02° source and 3.5× vertical relief. Compare at 1× too. The model separates the western wall into narrower steps than the illustration shows.
- The reference camera faces 90°W in the source atlas. The [scene](../../../src/scenes/trappist1.ts) rotates the surface 51° east for a focus at 39°W. Check the warmer light, both poles and the restored focus view. High-detail sampling reduces the radial blur visible in the neutral preview.
- The 4K maps keep the gap and ridge at normal distances. In a matched 1,664 px warm focus frame, 95% of channel differences from the 8K version were within four levels out of 255. Direct 8K preview worked, but both 8K JPEGs exceeded the [startup mip generator’s](../../../scripts/planet-mips.mjs) decoder budget. Use the Blender surveys for close inspection.
- For the approved build, a second compilation and bake matched all 68 source and export files byte for byte on the same host. Opening the packed scene in a fresh Blender process reproduced every 16-bit RGB sample of the 2,880 px matched frame. Use the [build guide](../../../tools/planet-art/trappist-1c/README.md) to repeat those checks and inspect the offline gallery.
