import { createHash } from 'node:crypto'
import { readFileSync, readdirSync } from 'node:fs'
import { posix } from 'node:path'
import { configDefaults, defineConfig } from 'vitest/config'
import react from '@vitejs/plugin-react'
import type { Plugin } from 'vite'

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

export default defineConfig({
  plugins: [react(), spiceAssets()],
  test: {
    environment: 'node',
    exclude: [...configDefaults.exclude, 'e2e/**'],
  },
})
