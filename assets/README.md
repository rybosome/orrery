# Registering images

[Image credits](../CREDITS.md) are generated from [attribution.json](attribution.json). Edit the manifest in a Git checkout. Its [JSON Schema](attribution.schema.json) provides field completion and validation.

## Add or replace an image

1. Verify the creator, source, applicable terms, credit line and any required permissions. For a replacement, check them again even if the filename stays the same.
2. Reuse a source only for the same underlying work. Otherwise add a source with a unique lowercase ID, creator, HTTPS source page, credit and rights policy. An original can link to its project documentation or commit. Preserve upstream credit lines. Use every relevant source ID for a composite.
3. Add an asset with a repository-relative path, description, origin and source IDs. Choose `original` for project work, `third-party` for an unchanged external file, or `derived` for a transformation. Describe edits in `modifications` for derived files. Include `generatedBy` when a repository script produces the image. For a new entry omit the hash until the next step.
4. Run the following from the root, using the exact path of the reviewed image.

```sh
pnpm assets:register public/static/textures/planets/jupiter.png
pnpm assets:credits
pnpm assets:check
```

Registration updates one SHA-256 digest. To register several new files, add and register one record at a time. Check the diff and commit the images, manifest, updated credits and any new generators together. When deleting an image remove its record and any unused sources, then regenerate credits.

The rights field selects a policy in [the checker](../scripts/assets.mjs). For a new policy add its identifier to the schema and its terms link to the checker. The Orrery identifier records project origin and grants no separate reuse license. For external work read the item's specific terms, including third-party restrictions. If provenance is unresolved, keep the file out of the change until it is established.

## Coverage and enforcement

The checker discovers tracked and nonignored untracked image files by extension throughout the checkout, including documentation, icons, social previews and historical comparison images. It skips Playwright golden PNGs under `e2e/*.spec.ts-snapshots/`. Dependencies and build output are ignored by Git. Add new image extensions to the discovery list and tests when introducing a new format. SPICE kernel provenance is separate.

CI runs the **Asset attribution** check on pull requests and pushes to main. Both deployment jobs use `pnpm build`, which verifies the inventory and credits before Vite runs. Checks are offline. They catch incomplete records, missing generators, changed bytes, broken internal references and stale credits. They cannot verify authorship, rights, external link availability or the accuracy of a credit.

## Migration evidence

The original [tspice texture table](https://github.com/rybosome/tspice/blob/f5346d17738e9ead7ce517c7078adec6a6eb445d/apps/tspice-viewer/public/textures/planets/README.md) documents the ten legacy planet, Sun and ring images. The [Earth upgrade before the directory rename](https://github.com/rybosome/tspice/blob/01788b3f49b40d6405c3f22cd3cbbc00e7750181/apps/tspice-viewer/public/textures/planets/README.md) documents all three full-size Earth layers. The Git blobs for those thirteen files match the migration audit. Later maps were documented in [Orrery's texture notes](https://github.com/rybosome/orrery/blob/6fd8fef55df1b4e47304e5a12062333b3f3fd468/public/static/textures/planets/README.md). The maintainer confirmed the icon artwork and both public screenshots.
