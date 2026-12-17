# The Crossing · Editable geography

Open the eye for **04 / Geography controls** in the Outliner. Use the subcollections to isolate a set of paths. Green paths mark the connected lowlands, violet the older uplands, red the thrusts, cyan the ivory deposits and yellow the ochre provinces. Each curve carries its source ID, kind and channel. Its display name records the first original knot.

Select a curve and press Tab. Toggle viewport overlays with Shift Alt Z. Drag a knot with G and use Radius in the N sidebar or Alt S for the angular half-width in degrees. **Show half-widths** in the Geometry Nodes modifier draws the approximate margins. The actual masks can shift where another surface cuts, buries or exposes that feature. Guides at 1.02 radii never render.

Keep one open polyline per stroke. Each needs at least two knots. Work in Edit Mode, retaining the object origin at the center. Keep the thrust knots in their original sequence. Avoid coincident neighbours and exact A–B–A turns. Moving an entire landmark also requires moving its local anchors in terrain.cpp and folds.hpp, its impact concentration in impacts.hpp or fragments.hpp, and the corresponding cameras and survey centers. Fronts directed west to east expose a southern face. Insert or remove knots as needed. Export uses direction, ignoring height. East offsets start at the matched meridian, 90°W in the source atlas, and increase toward +X in the initial view. North is +Z. The radius is 6,995 km.

## Export a revision

Return to Object Mode and save a copy. In the Python Console (Shift F4), run

    bpy.data.texts['controls.py'].as_module().export('//revision/geography.hpp')

Add `selected=True` after the path to update only selected strokes. Both modes write a complete header with original ordering and channel IDs. Unselected strokes use the embedded original. Choose a fresh path for each export.

From the external art root the same action is available with

    blender -b edited.blend --python-exit-code 1 -P src/controls.py -- --export revision/geography.hpp

Curve edits require a new bake. Use the exported geography.hpp in a separate copy of the production source and rebuild the terrain and all insets together. See the external build notes for the command. Scripts do not execute when opening the scene.
