import assert from 'node:assert/strict'
import { execFileSync } from 'node:child_process'
import { createHash } from 'node:crypto'
import { existsSync, mkdirSync, readdirSync, readFileSync, realpathSync, unlinkSync, writeFileSync } from 'node:fs'
import { endianness } from 'node:os'
import { basename, dirname, join, resolve, sep } from 'node:path'
import { fileURLToPath } from 'node:url'
import { PNG } from 'pngjs'

const reference = JSON.parse(readFileSync(new URL('./manifest.json', import.meta.url), 'utf8'))
const masterWidth = 4096
const sha256 = (bytes) => createHash('sha256').update(bytes).digest('hex')

function outputDirectory(path) {
  const repo = realpathSync(new URL('../../../', import.meta.url))
  const absolute = resolve(path)
  const out = existsSync(absolute) ? realpathSync(absolute) : join(realpathSync(dirname(absolute)), basename(absolute))
  if (out === repo || out.startsWith(repo + sep)) throw new Error('Choose a scratch directory outside the checkout')
  if (!existsSync(out)) mkdirSync(out)
  if (readdirSync(out).length) throw new Error(`Output directory must be empty: ${out}`)
  return out
}

function buildMaster(out) {
  const source = fileURLToPath(new URL('./fields.cpp', import.meta.url))
  const binary = join(out, 'fields')
  const master = join(out, 'master.f32')
  execFileSync(process.env.CXX || 'c++', ['-std=c++17', '-O3', '-ffp-contract=off', '-pthread', source, '-o', binary], {
    stdio: 'inherit',
  })
  try {
    execFileSync(binary, [master], { stdio: 'inherit' })
  } finally {
    unlinkSync(binary)
  }
  const raw = readFileSync(master)
  assert.equal(raw.length, masterWidth * (masterWidth / 2) * 16)
  return raw
}

function pack(field, width, height) {
  const image = new PNG({ width, height })
  const { scale, offset } = reference
  const k = masterWidth / width
  const total = [0, 0, 0]
  const peak = [0, 0, 0]
  // Each tier averages the same float master before quantization. The shader rebuilds the hood.
  for (let j = 0; j < height; j++) {
    for (let i = 0; i < width; i++) {
      const p = 4 * (j * width + i)
      for (let c = 0; c < 3; c++) {
        let x = 0
        for (let y = 0; y < k; y++) {
          const row = 4 * ((j * k + y) * masterWidth + i * k)
          for (let l = 0; l < k; l++) x += field[row + 4 * l + c]
        }
        x /= k * k
        const byte = Math.round(x * scale[c]) + offset[c]
        assert(byte >= 0 && byte <= 255, `Out of range at (${i}, ${j}) in channel ${c}`)
        image.data[p + c] = byte
        const error = (byte - offset[c]) / scale[c] - x
        total[c] += error * error
        peak[c] = Math.max(peak[c], Math.abs(error))
      }
      image.data[p + 3] = 255
    }
  }

  const bytes = PNG.sync.write(image, { colorType: 2, deflateLevel: 9, deflateStrategy: 0 })
  const pixels = PNG.sync.read(bytes).data
  assert(pixels.equals(image.data), 'PNG round trip changed the weather fields')
  let rgbaMipBytes = 0
  for (let w = width, h = height; w >= 1; w /= 2, h = Math.max(1, h / 2)) rgbaMipBytes += w * h * 4
  const info = {
    width,
    height,
    fileBytes: bytes.length,
    rgbaMipBytes,
    sha256: sha256(bytes),
    decoded: sha256(pixels),
    rms: total.map((x) => Math.sqrt(x / (width * height))),
    peak,
  }
  return { bytes, info }
}

if (process.argv.length !== 3 || !process.argv[2] || process.argv[2] === '--help') {
  console.log('Usage: node tools/planet-art/uranus/release.mjs <external-output-directory>')
  process.exit(process.argv[2] === '--help' ? 0 : 1)
}

assert.equal(endianness(), 'LE', 'The approved float master requires a little-endian host')
const out = outputDirectory(process.argv[2])
const raw = buildMaster(out)
const field = new Float32Array(raw.buffer, raw.byteOffset, raw.length / 4)
const { version, scale, offset } = reference
const result = { version, master: sha256(raw), scale, offset, textures: {} }
console.log('master.f32', result.master)
for (const [tier, { width, height }] of Object.entries(reference.textures)) {
  const { bytes, info } = pack(field, width, height)
  result.textures[tier] = info
  writeFileSync(join(out, tier + '.png'), bytes, { flag: 'wx' })
  console.log(tier, 'PNG', info.sha256, 'RGBA', info.decoded)
}

// Keep the candidate and its measurements for diagnosis even on a different toolchain.
writeFileSync(join(out, 'manifest.json'), JSON.stringify(result, null, 2) + '\n', { flag: 'wx' })
assert.deepEqual(result, reference)
console.log(`Verified Uranus ${version} master, PNG files and decoded pixels in ${out}`)
