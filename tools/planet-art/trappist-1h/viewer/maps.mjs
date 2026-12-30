import assert from 'node:assert/strict'
import manifest from '../../../../assets/attribution.json' with { type: 'json' }
const color = 'cee5ff',
  normalScale = 1.75
const files = {}
for (const [field, suffix, width] of [
  ['albedo', '4k.jpg', 4096],
  ['normal', '2k.jpg', 2048],
  ['roughness', '2k.jpg', 2048],
]) {
  const name = 'trappist-1h-' + field + '-' + suffix
  const path = 'public/static/textures/planets/' + name
  const entry = manifest.assets.find((a) => a.path === path)
  assert(entry, 'Missing credit for ' + name)
  files[field] = { name, path, width, sha256: entry.sha256 }
}
export { files, color, normalScale }
