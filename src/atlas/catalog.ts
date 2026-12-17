import { gunzipSync } from 'fflate'
import { resolveVitePublicUrl } from '../scene/resolveVitePublicUrl'
import { type Reference } from './systems'

type RecordRow = [number, number, number, number, string, boolean?]
const url = (file: string) => resolveVitePublicUrl('static/atlas/' + file)

async function fetchLayer(kind: Reference['kind']): Promise<Reference[]> {
  const r = await fetch(url(kind + 's.bin'))
  if (!r.ok) throw Error('Missing ' + kind + ' layer')
  const rows: RecordRow[] = JSON.parse(new TextDecoder().decode(gunzipSync(new Uint8Array(await r.arrayBuffer()))))
  return rows.map(([x, y, distance, weight, name, named = !!name]) => ({ kind, x, y, distance, weight, name, named }))
}

export type Catalog = { stars: Reference[]; clusters: Reference[]; disk?: HTMLImageElement }

// Share completed and in-flight downloads, but retry failed layers on reopen.
function layer<T>(load: () => Promise<T>) {
  let pending: Promise<T> | undefined
  return () =>
    (pending ??= load().catch((error) => {
      pending = undefined
      throw error
    }))
}

/** The small catalogs can render while the much larger illustration is still loading. */
export const layers = [
  layer(async () => ({ stars: await fetchLayer('star') })),
  layer(async () => ({ clusters: await fetchLayer('cluster') })),
  layer(async () => {
    const disk = new Image()
    disk.src = url('milky-way.jpg')
    await disk.decode()
    return { disk }
  }),
]
