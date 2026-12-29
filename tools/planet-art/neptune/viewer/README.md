# Replay the Neptune portrait in Sol

From the repository root, run `pnpm build` and `pnpm preview --host 127.0.0.1 --port 4527 --strictPort`. In another terminal with Playwright Chromium installed, run the following command.

```sh
node tools/planet-art/neptune/viewer/capture.cjs http://127.0.0.1:4527 /tmp/neptune-sol
```

[Four paused snapshots](views.json) preserve the ordinary Sol camera, lighting and sky. Append any path to the server origin to open it interactively. The script reads the camera and clock back through the System panel. It saves unmodified center crops and a comparison against the [approved V89b frames](../../../../docs/planet-art/neptune/benchmark/frames/). The storm comes into view at ET +13,390.2 s, the reverse at +42,129.9 s. Both use the same 40° phase and 1.5 exposure.

The reference setup used desktop Chromium on Metal at 1440 × 960 and device pixel ratio 1. The canvas is 1406 × 926. The 884 px crops use the full maps and the 176 px crops use medium. Full detail needs a device reporting more than 2 GiB of memory or no memory hint. The viewer chooses the level from the projected globe diameter. The tool makes no texture overrides.

Compare RGB components wherever a reference pixel has a channel above 35. The 95th percentile should stay within two 8-bit steps on a comparable renderer. Inspect the limb and faint strands separately. Sky stars, subpixel coverage, device precision and display settings can affect the result. The [Sol portrait](../../../../docs/planet-art/neptune/sol.png) is the original v01 focus crop. Keep the reference fixed when testing changes.
