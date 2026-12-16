import { createHash } from 'node:crypto'
import { readFileSync, readdirSync, statSync } from 'node:fs'
import { posix } from 'node:path'
import { configDefaults, defineConfig } from 'vitest/config'
import react from '@vitejs/plugin-react'
import type { Plugin } from 'vite'
import { mip } from './scripts/planet-mips.mjs'

// Keep the canonical public files available to old links and kernel tooling.
// Only the content-addressed copies get long-lived caching on Pages.
function spiceAssets(): Plugin {
  const versions: Record<string, string> = {}
  return {
    name: 'orrery-spice-assets',
    apply: 'build',
    config() {
      const kernels = readdirSync('public/static/kernels', { recursive: true, withFileTypes: true })
        .filter((entry) => entry.isFile())
        .map((entry) => posix.join(entry.parentPath.replaceAll('\\', '/'), entry.name).slice('public/'.length))
      for (const path of [...kernels, 'static/backend-wasm/dist/tspice_backend_wasm.wasm']) {
        const hash = createHash('sha256')
          .update(readFileSync('public/' + path))
          .digest('hex')
          .slice(0, 20)
        versions[path] = 'static/immutable/' + hash + '/' + posix.basename(path)
      }
      return { define: { 'import.meta.env.ORRERY_SPICE_ASSETS': JSON.stringify(versions) } }
    },
    buildStart() {
      for (const [path, fileName] of Object.entries(versions)) {
        this.emitFile({ type: 'asset', fileName, source: readFileSync('public/' + path) })
      }
    },
  }
}

function previewMaps(): Plugin {
  const folder = 'static/textures/planets/'
  const paths = readdirSync('public/' + folder)
    .filter((file) => /\.(jpg|png)$/.test(file) && statSync('public/' + folder + file).size > 500_000)
    .map((file) => [folder + file, 'static/mips/' + file + '.png'] as const)
  return {
    name: 'preview-textures',
    config() {
      return { define: { 'import.meta.env.ORRERY_MIPS': JSON.stringify(Object.fromEntries(paths)) } }
    },
    configureServer(server) {
      const cache = new Map<string, Buffer>()
      server.middlewares.use((req, res, next) => {
        const entry = paths.find(([, path]) => req.url === '/' + path)
        if (!entry) return next()
        const [source, path] = entry
        if (!cache.has(path)) cache.set(path, mip(source))
        res.setHeader('Content-Type', 'image/png')
        res.end(cache.get(path))
      })
    },
    generateBundle() {
      for (const [source, fileName] of paths) this.emitFile({ type: 'asset', fileName, source: mip(source) })
    },
  }
}

export default defineConfig({
  plugins: [react(), spiceAssets(), previewMaps()],
  test: {
    environment: 'node',
    exclude: [...configDefaults.exclude, 'e2e/**'],
  },
})
