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

// The liquid mask is small but still belongs to the complete startup group.
// The six square regional maps only load on approach and need no previews.
function startupMap(source: string) {
  if (/\/kepler-47[bcd]-/.test(source))
    return mip(source, { width: 512, format: source.endsWith('-color.jpg') ? 'srgb' : ['opacity', 'linear', 'linear'] })
  if (/\/trappist-1[efg]-/.test(source))
    return mip(source, {
      width: 512,
      format: /-albedo(-4k)?\.jpg$/.test(source) ? 'srgb' : ['linear', 'linear', 'linear'],
    })
  return mip(source)
}

function previewMaps(): Plugin {
  const folder = 'static/textures/planets/'
  const paths = readdirSync('public/' + folder)
    .filter((file) => {
      if (!/\.(jpg|png)$/.test(file)) return false
      if (/^kepler-47[bcd]-/.test(file)) return !file.endsWith('-crossing.png')
      // The smaller material maps on f and g need the same 512-wide previews as their ice color.
      if (/^trappist-1[fg]-/.test(file)) return true
      if (file.startsWith('trappist-1e-')) return !file.startsWith('trappist-1e-strait-')
      return statSync('public/' + folder + file).size > 500_000
    })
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
        if (!cache.has(path)) cache.set(path, startupMap(source))
        res.setHeader('Content-Type', 'image/png')
        res.end(cache.get(path))
      })
    },
    generateBundle() {
      for (const [source, fileName] of paths) this.emitFile({ type: 'asset', fileName, source: startupMap(source) })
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
