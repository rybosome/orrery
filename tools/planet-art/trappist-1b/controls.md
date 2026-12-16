# Editing the Drowned Ring

In the Outliner, open the eye for **04 / Geography controls**. Hide groups to isolate the copper rim, yellow islands, violet basins or blue lava sheets. Each curve is a centerline. Its name gives its source ID and starting position. Lava episodes run from oldest to youngest.

Select a curve and press Tab. Turn on viewport overlays with Shift Alt Z if needed. Move knots with G. Use the N sidebar's Radius field or Alt S to edit the half-width in degrees. In Modifiers, **Show half-widths** adds two approximate margins. These follow the nominal widths before erosion, overlapping strokes and burial. The guides sit 2% above the body and never render.

Keep one open polyline per stroke. Adding or deleting individual knots is fine. Use Edit Mode so the object's origin stays at the center. Export uses the direction of each point, ignoring its height. Zero longitude here faces the A3 camera at 90°W. Positive angles run east toward +X. North is +Z.

## Export a revision

Return to Object Mode and save a copy. In the Python Console (Shift F4), run

    bpy.data.texts['controls.py'].as_module().export('//revision/geography.hpp')

Add `selected=True` after the path to update only selected strokes. Both modes write a complete header, preserving order and episode IDs. Unselected strokes use the embedded original. Use a new directory for each export.

From the command line, the equivalent is

    blender -b edited.blend --python-exit-code 1 -P tools/planet-art/trappist-1b/controls.py -- --export revision/geography.hpp

## Rebuild

Curve edits do not change existing baked maps. Run the rebuild script from the checkout root, supplying the edited header as the second argument. See [the build instructions](README.md). To install guides in a fresh scene, call `controls.install(path_to_geography_hpp)` before saving. No Python runs automatically when the file opens.
