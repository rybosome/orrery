# Uranus in northern spring / C22b / 10 November 2022

Press F12 for the northern portrait. The Standard view and Sol compositor are paired.
Timeline markers are independent cameras. Set output dimensions from the camera name
when changing frames. The Sun vector, ring visibility and ring sampling are keyed.
The timeline changes viewpoints while the date stays fixed. The weather stays fixed on Uranus.

- 01 north 1200 × 1200 • 40° phase, no rings
- 02 north150 180 × 180 • 150 px disk
- 03 brow 1660 × 1080 • both wisps
- 04 cloud164 1550 × 860 • 41.5° N
- 05 cloud188 1550 × 860 • 34° N
- 06 limb 720 × 1080 • sunlit limb
- 07 dusk 720 × 1080 • terminator
- 08 south 1200 × 1200 • startup lighting
- 09 epoch 1200 × 1200 • near opposition
- 10 thread 2080 × 1060 • foreground arc
- 11 thread-crop 1180 × 460 • right ansa
- 12 system 1970 × 1780 • northern ring opening
- 13–20 polar, equatorial, southern and ringless controls
- 21–50 crossing 14° S to 15° N at one degree per frame, following station 10

Edit the selected globe in the Shader Editor. The first group exposes polar haze,
collar, cloud, winter, limb and optical controls. Tab enters the node graph. Packed
float channels carry latitude distortion, C22b detail, cloud density and northern
haze. The node graph computes a directional response per hit. Moving the Sun empty
changes the lighting. Copy the keyed poses before editing. Black space, transparency,
display curve and ring coverage are combined by the compositor on F12.

Use the separate ring group to edit coverage or flux. If a different focal length
is needed, update its keyed Focal pixels value. All ten circular components share
the existing coverage profile. Thin lines are sensitive to final display scaling.

Fields derived from local artwork using NASA/ESA Hubble OPAL GO 16995 rotation B
as structural evidence. These are illustrations. Fine shapes and the unseen south
are inferred. No external texture or startup script is required. Accompanying studio
source and the project weather source reproduce the editable state.
