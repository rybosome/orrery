# The Cleft · Editing the geography

In the Outliner open the eye for **04 / Geography controls** and isolate the layers you need. Violet traces the pale crust, green the outer basalts and blue the deep cleft. Pink marks the stranded remnants, red the normal faults, cyan the silvery rock and amber the bronze exposures. These curves are drawing guides at 1.02 radii and never render. Their numerical channels belong to the terrain generator. Only normal faults have nonzero channels (1–31).

Select a curve and press Tab. Shift Alt Z toggles overlays. Move knots with G and adjust Radius with Alt S or the sidebar. The radius holds the angular half-width in degrees. Enable **Show half-widths** on the Geometry Nodes modifier to show approximate margins. Surface breaks, exposure, burial and later impacts change the contact in the final maps.

Each stroke needs one open polyline with at least two knots. Work in Edit Mode, preserving object origins and the direction of faults. Avoid coincident neighbors and U-turns. Keep widths between 0° and 90°, excluding both limits. The exporter follows the direction of each knot, ignoring height. The matched view looks from −Y, east offsets increase toward +X and north is +Z. The center meridian is 90°W in the source atlas. The physical radius is 5,026 km.

## Exporting a revision

Return to Object Mode and save a copy. Use the Python Console (Shift F4) to run

    bpy.data.texts['controls.py'].as_module().export('//revision/geography.hpp')

Add `selected=True` after the path to replace only selected strokes. Each export writes a complete header with the original stroke order and channel IDs. Unselected paths in a partial export use the embedded source. Choose a fresh filename every time.

From the external project directory the same operation is available with

    blender -b edited.blend --python-exit-code 1 -P src/controls.py -- --export revision/geography.hpp

Curve edits need a new bake. Use the new header in a separate source revision and regenerate the entire sphere and all surveys together. When moving a landmark, check the local terrain and impact coordinates as well as the camera and survey centers. Keep the original packed scene for comparison.
