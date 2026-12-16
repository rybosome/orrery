import type { KernelPack, SpiceAsync } from '@rybosome/tspice'
import { spiceClients } from '@rybosome/tspice'

import { resolveVitePublicUrl } from '../scene/resolveVitePublicUrl.js'

export type ViewerSpiceClientBundle = {
  spice: SpiceAsync

  /** Terminate the underlying worker + cleanup transports. */
  dispose: () => void
}

// Only production builds emit content-addressed copies. Keep the original
// virtual kernel paths (and arbitrary external packs) unchanged.
function assetPath(url: string) {
  const versions: Record<string, string> = import.meta.env.ORRERY_SPICE_ASSETS ?? {}
  return versions[url] ?? url
}

/**
 * Viewer entrypoint for initializing a worker-backed `SpiceAsync` client.
 */
export async function createSpiceClient(pack: KernelPack): Promise<ViewerSpiceClientBundle> {
  const staticWasmUrl = resolveVitePublicUrl(assetPath('static/backend-wasm/dist/tspice_backend_wasm.wasm'))
  const resolvedPack: KernelPack = {
    ...pack,
    kernels: pack.kernels.map((kernel) => ({ ...kernel, url: assetPath(kernel.url) })),
    baseUrl: resolveVitePublicUrl(pack.baseUrl ?? './'),
  }

  const { spice, dispose: disposeAsync } = await spiceClients
    .caching({
      maxEntries: 10_000,

      // SPICE queries are deterministic for a given op+args, so LRU-only is
      // sufficient. (TimeStore quantization also keeps the key space sane.)
      ttlMs: null,
    })
    .withKernels(resolvedPack)
    .toWebWorker({ wasmUrl: staticWasmUrl })

  const dispose = (): void => {
    void disposeAsync().catch((err) => console.warn('Spice worker dispose failed', err))
  }

  return { spice, dispose }
}
