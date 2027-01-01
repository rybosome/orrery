# Following Epsilon · Native M studio

This file opens the normal focus in Cycles against black. Use F12 for the independent foreground. The WebGL sky is outside the native scene. The scripted EXRs have a transparent surround. The atmosphere, ring light, transmission, oblate silhouette, eclipse and cast shadow are all calculated here.

**Navigate.** The first 27 timeline markers correspond to the stills in views.json, then 28 is the withheld pose. The six-second descent runs from frames 29 through 173 inclusive at 24 fps. Set Output Properties to the dimensions at the end of the active camera name when changing marker. All motion frames use 1406 × 926. Use the rendered camera or F12. Solid view shows the physical sampling carrier with no opacity texture applied.

**Relight.** On a duplicate, move the Sun object on its keyed frame. Its location is a direction relative to the origin. The native Sun angle is keyed to the full angular diameter. For a new physical distance in km, use 2 × 695700 / distance in radians. The periapse empty supplies the in-plane direction. Keep it on Z = 0. Rotate that control independently from the clouds. The geometry and M light gains are native shader inputs.

**Inspect.** The three editable groups describe C22b, the eccentric and inner profiles, and one interval of the absorbing slab. Open the second group to see the measured radial shape and the 41 intervals. Adjust the source gains and optical depth integral in the material panel. If you change the lens or resolution also set the keyed Focal pixels node inside the second group to output width × lens mm / 36. The material expects square pixels and a 36 mm horizontal sensor.

**Frame.** +Z is IAU north. A Blender unit spans 2555.9 km. The material computes a variable-width ellipse from the periapse control. Nine inner rings use circular centers. Rays meet the sheet in depth order. A transparent closure passes the absorbed fraction's complement. The separate analytic source uses each ray’s actual phase and elevation. The native Sun illuminates the planet through the rings. Mutual light and multiple scattering are omitted from this direct-light reference.

The packed M.json and Cameras.json records preserve the target and shot settings. Automatic script execution is unnecessary. Save experiments under a new filename to preserve this edition.
