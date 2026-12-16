# TRAPPIST-1 b · The Drowned Ring

[Approved globe](approved/A3-flooded-basin.png) · [Regional study](approved/A3-breach-study.png) · [Rebuild and edit](../../../tools/planet-art/trappist-1b/README.md) · [All seven briefs](../trappist-1.md)

![Approved A3 globe, Cycles render and 4K neutral preview](benchmark.jpg)

## What the art direction settled

Three rounds of generated concept studies explored the shape that should remain legible across the room. The first compared a flooded basin, broad lava plains and branching fans. The second applied the same rich copper against near-black and the same ancient cratered character to those compositions. The third varied how much of the ring survived. A3 combined the single broken arc with the sweep of dark plains. Its southwest opening connects the basin floor to the surrounding plain. Keep the small ray crater in the south subordinate to it.

A useful concept prompt describes a photograph and a relationship. For b the essential instruction was to frame the entire disk against black, north up, with a neutral exposure and light from the right. Send a broad, dark diagonal across old copper highlands. Let it surround the northeastern wall of one large basin and bury most of its southwestern side. Leave only a few isolated peaks along that missing curve. No incandescent cracks, clouds or haze. The [breach study](approved/A3-breach-study.png) then explored a smaller crater inundated from the same lowland.

Both PNGs are original generated illustrations approved as art references. The globe governs the major composition. The independently generated study describes edges, burial and texture. Its individual craters and its apparent scale differ from the globe. Neither image is sampled by the material generator.

## What the evidence supports

The [adopted system model](../../../custom-kernels/trappist-1/README.md) sets the frame and rotation. Its [orbital sources](../../../custom-kernels/trappist-1/research/sources.md) and [Agol et al.](https://doi.org/10.3847/PSJ/abd022) constrain the physical setting. Use 7,119 km for this scene’s reference radius.

The [two-band eclipse analysis](https://www.nature.com/articles/s41550-024-02428-z) illustrates the ambiguity of thermal measurements. The [subsequent phase curve](https://www.nature.com/articles/s41550-026-02806-9) favors limited redistribution of heat and allows an exposed dark surface. The model here adopts that interpretation. Thin gas remains possible. Surface color, the particular volcanic history and the survival of old crust are speculative. Copper describes a hue. The material is matte rock.

These photographs supplied specific visual tests. Open them at their original scales before adapting their shapes to another world.

| Analogue                                                                                                                                             | Question to take back to the model                                                           |
| ---------------------------------------------------------------------------------------------------------------------------------------------------- | -------------------------------------------------------------------------------------------- |
| [MESSENGER, Mercury](https://science.nasa.gov/photojournal/thickness-of-lavas-on-mercury/)                                                           | Does a drowned rim cast a weaker shadow than a younger impact nearby?                        |
| [LROC, lunar kipuka](https://www.lroc.im-ldi.com/images/671) and [Archimedes](https://science.nasa.gov/photojournal/archimedes-mare-flooded-crater/) | Does the smooth floor pass through a breach at the height of the adjoining plain?            |
| [Mars, Daedalia Planum](https://science.nasa.gov/photojournal/overlapping-lobate-lava-flows-in-daedalia-planum/)                                     | Which flow interrupts the older margin? Does its edge have both long reaches and short toes? |
| [Galileo, Zamama on Io](https://science.nasa.gov/photojournal/lava-flows-at-zamama-io/)                                                              | Does the dark field divide and reunite around obstacles?                                     |
| [Landsat, Mauna Loa](https://science.nasa.gov/earth/earth-observatory/the-summit-of-mauna-loa-hawaii-4042/)                                          | Can separate episodes be recognized within one province?                                     |

## The invented history and its implementation

1. Thick early crust survives in two broad uplands on the reference side and a distinct massif on the opposite side. A long history of impacts leaves overlapping bowls. Large scars develop slumped terraces, variable rim survival and softer floors. An exceptional basin loses its southwestern sector.
2. Extension opens troughs across the crust. Repeated eruptions fill the lowest ground. The surface model compares the old bed with the available lava so intervening peaks remain islands. Sheets pass inside and outside the old rim, isolating the surviving arc. Broad rises and collapsed vents give the reverse hemisphere its own structure.
3. Later flows cover portions of earlier lobes. Cooling leaves shallow scarps, wrinkle ridges and contraction cracks. A sparse younger impact population cuts the plains and throws lighter debris over old and new terrain alike.

[Geography](../../../tools/planet-art/trappist-1b/geography.hpp) holds 92 variable-width paths. They are also editable as Blender curves. [Terrain](../../../tools/planet-art/trappist-1b/terrain.cpp) evaluates their relationships and eight volcanic episodes on the sphere. [Impacts](../../../tools/planet-art/trappist-1b/impacts.hpp) handles both crater populations. [Distributaries](../../../tools/planet-art/trappist-1b/breach.hpp) add ten local tongues of basalt with their own fronts and roughness. Spatial variation follows those events. Adding more grain alone would leave no evidence of their order.

## Why the later passes mattered

![Four views of the smaller crater, comparing the concept with three stages of wall preservation](breach.jpg)

The early globe was orange and mottled. Defining broad sheets and suppressing excess contrast on older rims made the ring easier to see. The local problem then became clearer. In pass 04 almost none of the little crater’s western wall survived. Raising it in pass 05 produced a heavy hook. The final two passes lowered selected sectors, cut a gap through a weak block, removed competing pits and let the younger plain continue across the floor. Those decisions changed the shape of the wall under every light.

The 16K globe resolves about 2.73 km per equatorial texel. The breach and crest receive their own 4K surveys at roughly 342 and 671 meters per central texel. They sample the same spherical field. Blender feathers them into the global material. The source elevations retain true units. Cycles uses 4.3× relief for legibility, a 5.5° light source and a mixture of rough diffuse and Lommel–Seeliger response. Compare at 53° phase from 4.3 radii with a 91% disk before trying other angles.

## What to compare on a rebuild

- Check the dark gap, the relative size of the pale ray crater, and the quieter texture of the flooded plains. A3 has longer sweeping margins and some darker shadows than the model. Preserve physically consistent lighting as the camera moves.
- The neutral preview uses a smooth sphere, ambient fill and the global maps. The 4K set retains the landmark at normal distances. The 8K version resolves more small islands. Both lose the regional displacement and its shadows.
- The source atlas view centers on 90°W. The [scene integration](https://github.com/rybosome/orrery/pull/55) applies 37° of eastward alignment for a 53°W body-frame focus. It also uses the system’s warmer light, night-side attenuation and higher-detail polar sampling. Check the scene separately from the neutral preview.
- The full rebuild writes an interactive comparison gallery, a coordinate atlas and diagnostic sheets. Inspect those alongside the originals. A byte match on one host is useful evidence of reproducibility. It cannot decide whether a revised model looks better.
