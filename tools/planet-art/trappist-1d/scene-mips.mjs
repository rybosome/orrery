#!/usr/bin/env node
// Audit the actual app's startup path separately from Chromium's JPEG decoder.
// Node 22. Outputs and all scratch files stay in a fresh, external folder.
import { createHash } from 'node:crypto'
import { readFileSync } from 'node:fs'
import { copyFile, mkdir, mkdtemp, readFile, rm, writeFile } from 'node:fs/promises'
import { createRequire } from 'node:module'
import { join, resolve } from 'node:path'
import { pathToFileURL, fileURLToPath } from 'node:url'
import { parseArgs } from 'node:util'

export const sha = (data) => createHash('sha256').update(data).digest('hex')
export const defaultRepo = process.env.ORRERY ?? fileURLToPath(new URL('../../../', import.meta.url))
export const channels = ['albedo.jpg', 'normal.jpg', 'roughness.png']
export const dest = (file, width) => 'trappist-1d-' + file.replace('.', '-' + width / 1024 + 'k.')
export const asJson = (obj) => JSON.stringify(obj, null, 2) + '\n'
export const save = (path, data) => writeFile(path, data, { flag: 'wx' })
export const info = async (path) => {
  const data = await readFile(path)
  return { bytes: data.length, sha256: sha(data) }
}

function dimensions(data) {
  if (data.toString('ascii', 1, 4) === 'PNG')
    return { width: data.readUInt32BE(16), height: data.readUInt32BE(20), format: 'png' }
  if (data.readUInt16BE(0) !== 0xffd8) throw Error('Expected a JPEG or PNG')
  // Record component subsampling from the SOF rather than assuming export settings.
  for (let i = 2; i + 9 < data.length; ) {
    if (data[i] !== 0xff) throw Error('Invalid JPEG marker')
    if (data[i + 1] === 0xff) {
      i++
      continue
    }
    const code = data[i + 1]
    if ([0xc0, 0xc1, 0xc2].includes(code)) {
      const components = Array.from({ length: data[i + 9] }, (_, j) => {
        const factor = data[i + 11 + 3 * j]
        return [factor >> 4, factor & 15]
      })
      return { width: data.readUInt16BE(i + 7), height: data.readUInt16BE(i + 5), format: 'jpeg', components }
    }
    i += 2 + data.readUInt16BE(i + 2)
  }
  throw Error('No JPEG frame')
}

export async function checkMips(repo, maps, out) {
  const tool = join(repo, 'scripts/planet-mips.mjs')
  const local = createRequire(join(repo, 'package.json'))
  const decoder = local.resolve('jpeg-js/lib/decoder.js')
  const [vite, source, decoderSource] = await Promise.all([
    readFile(join(repo, 'vite.config.ts'), 'utf8'),
    info(tool),
    readFile(decoder, 'utf8'),
  ])
  if (!vite.includes('size > 500_000') || !vite.includes('source: mip(source)')) throw Error('Recheck app mip policy')
  const { mip } = await import(pathToFileURL(tool))
  const folder = join(out, 'mips')
  await mkdir(folder)
  const scratch = await mkdtemp(join(out, '.mip-'))
  const cwd = process.cwd()
  const report = {
    ok: true,
    node: process.version,
    generator: source,
    viteSha256: sha(vite),
    jpegJs: local('jpeg-js/package.json').version,
    decoderSha256: sha(decoderSource),
    defaultLimitMiB: Number(decoderSource.match(/maxMemoryUsageInMB:\s*(\d+)/)?.[1]) || null,
    files: {},
  }
  try {
    await mkdir(join(scratch, 'public'))
    process.chdir(scratch)
    for (const file of channels) {
      const path = join(maps, file)
      const original = readFileSync(path)
      const frame = dimensions(original)
      if (frame.width !== 2 * frame.height || (report.width && report.width !== frame.width))
        throw Error('Check map dimensions for ' + file)
      report.width = frame.width
      const name = dest(file, frame.width)
      const record = (report.files[file] = {
        ...frame,
        name,
        bytes: original.length,
        sha256: sha(original),
        usesMip: original.length > 500000,
      })
      if (!record.usesMip) continue
      await copyFile(path, join(scratch, 'public', name))
      // Exercise the real synchronous generator once per surface file. Continue
      // after a rejected JPEG to report *both* failures and test the PNG.
      let data
      try {
        data = mip(name)
      } catch (error) {
        report.ok = false
        record.failure = error.message
        continue
      }
      const size = dimensions(data)
      if (size.width !== 192 || size.height !== 96 || size.format !== 'png')
        throw Error('Unexpected startup dimensions')
      record.mip = { ...size, bytes: data.length, sha256: sha(data) }
      await save(join(folder, name + '.png'), data)
    }
    const records = Object.values(report.files)
    report.transferBytes = records.reduce((total, r) => total + r.bytes, 0)
    report.startupBytes = report.ok ? records.reduce((total, r) => total + (r.mip?.bytes ?? r.bytes), 0) : null
    report.rgba8BaseMiB = (3 * 4 * report.width ** 2) / 2 / 2 ** 20
    report.rgba8WithMipsMiB = 0
    for (let w = report.width, h = report.width / 2; ; w = Math.max(1, w >> 1), h = Math.max(1, h >> 1)) {
      report.rgba8WithMipsMiB += (3 * 4 * w * h) / 2 ** 20
      if (w === 1 && h === 1) break
    }
    await save(join(out, 'mips.json'), asJson(report))
    console.log(
      'Startup maps',
      report.width,
      report.ok ? 'PASS' : 'FAIL',
      report.startupBytes,
      records.filter((r) => r.failure).map((r) => r.name + ' ' + r.failure),
    )
    return report
  } finally {
    process.chdir(cwd)
    await rm(scratch, { recursive: true, force: true })
  }
}

if (process.argv[1] && pathToFileURL(process.argv[1]).href === import.meta.url) {
  const str = { type: 'string' }
  const { values } = parseArgs({ options: { repo: str, maps: str, out: str } })
  if (!values.maps || !values.out) throw Error('node scene-mips.mjs --maps DIR --out NEW_DIR [--repo DIR]')
  const out = resolve(values.out)
  await mkdir(out, { recursive: true })
  const report = await checkMips(resolve(values.repo ?? defaultRepo), resolve(values.maps), out)
  if (!report.ok) process.exitCode = 2
}
