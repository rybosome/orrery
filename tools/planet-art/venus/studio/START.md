# Venus / The deeper fold

The selected object holds the art controls. Open Object Properties › Custom
Properties and render frame 1 with F12. In camera view, use Rendered shading
to inspect materials. The pale solid-mode globe shows the support geometry.

## Ways to explore

- Frames 1–13 cover the approved studies. Frame 1 is the 40° portrait,
  frame 2 the 150 px glance, frame 5 the branch and frame 12 the 155° arc.
- Frames 14–16 hold the two study camera attitudes and the motion lens.
  Frames 17–39 use saved Sol geometry and irradiance. Frame 17 is J2000.
  Frame 18 shows the tilted focus at the weather epoch.
- Frames 40–42 are distant photometry views at 0°, 170° and 175°.
- Frames 101–281 advance six simulated hours at 3,600×. Frames 301–2101
  advance one hour at 60×. Both use the 480 × 480 motion camera. The
  first and last frame are included. The timeline runs at 30 fps.
- Frames 2201–2740 follow the 18-second approach at 1024 × 768. The Sun
  and clouds hold still in the body frame while the perspective camera
  moves through all 540 approved positions.

Set Output Properties › Resolution to the pixel dimensions in the selected
camera name when changing formats. Blender stores this setting per scene.
The default 800 × 800 is correct for the portrait and every Sol study.
Set a preview range to play a clip in isolation. The gaps between clips
are for editing. The builder applies exact sizes for batch work.

## Controls

Drift h adds local hours anywhere along the keyed timeline. Use Cloud relief,
Layer km, Shadow weight and Haze scale for look development. Review curve
at 1 gives the approved shoulder with Standard sRGB. Set it to 0 to export
32-bit scene-linear RGB OpenEXR without compression of the highlights.
The light follows the vector from Venus to the object named Sol. Move it
to relight at a selected frame. Its energy is relative to 0.72333 AU.
Its angle is the apparent angular diameter in radians. Scrubbing restores
the keyed light. No Python startup scripts are needed.

## Model

One Blender unit spans 6,121.8 km. +Z points north, +X is the prime meridian
and +Y is 90° east in IAU_VENUS. A transparent emitting shell adds the
upper haze. An opaque second mesh evaluates the two reflecting cloud levels
with curved sightlines and projected shadows. The two inner spheres give
the nominal lower and solid radii for inspection. The support margin on
the opaque mesh compensates for chord error. Its optical edge is analytic.

The Shader Editor opens native node groups for ray geometry, wind, layered
reflectance, V-band normalization, solar quadrature, air and display.
This is a directional single-scatter approximation with empirical phase
and artistic contrast. The emission sockets return calculated radiance.
Additional Blender lamps do not participate in that calculation.
Weather away from the observed region is an artistic completion.
The cloud clock is a reversible visual model, without predictive skill.

Adapted from Watanabe et al., Akatsuki UVI, ISAS/JAXA DARTS, CC BY 4.0.
https://doi.org/10.17597/isas.darts/vco-00300
https://creativecommons.org/licenses/by/4.0/
The artists registered and filtered UV imagery, interpreted color and
depth, completed the globe and simulated motion and lighting.
