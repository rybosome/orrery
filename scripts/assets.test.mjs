import { execFileSync } from 'node:child_process'
import { mkdirSync, mkdtempSync, readFileSync, rmSync, writeFileSync } from 'node:fs'
import { tmpdir } from 'node:os'
import { join } from 'node:path'
import { afterEach, beforeEach, expect, it } from 'vitest'
import { audit, digest, run } from './assets.mjs'

let root, data, image, manifest
const save = () => writeFileSync(manifest, JSON.stringify(data))
beforeEach(() => {
  root = mkdtempSync(join(tmpdir(), 'orrery-assets-'))
  execFileSync('git', ['init', '-q'], { cwd: root })
  mkdirSync(join(root, 'assets'))
  manifest = join(root, 'assets/attribution.json')
  image = join(root, 'a.PNG')
  writeFileSync(image, 'first')
  data = {
    sources: [
      { id: 'art', creator: 'Artist', credit: 'Illustration', rights: 'Orrery', url: 'https://example.org/art' },
    ],
    assets: [
      { path: 'a.PNG', origin: 'original', sources: ['art'], description: 'Test drawing', sha256: digest(image) },
    ],
  }
  save()
})
afterEach(() => rmSync(root, { recursive: true, force: true }))

it('discovers new images anywhere and excludes only ignored files and Playwright baselines', () => {
  const folder = join(root, 'e2e/view.spec.ts-snapshots')
  mkdirSync(folder, { recursive: true })
  writeFileSync(join(folder, 'view.png'), 'test')
  writeFileSync(join(root, '.gitignore'), 'dist/\n')
  mkdirSync(join(root, 'dist'))
  writeFileSync(join(root, 'dist/output.jpg'), 'build')
  writeFileSync(join(root, 'assets/new map.ktx2'), 'new')
  expect(audit(root, data)).toEqual(['Missing attribution for assets/new map.ktx2'])
})

it('detects a deleted tracked asset even before staging', () => {
  execFileSync('git', ['add', 'a.PNG'], { cwd: root })
  rmSync(image)
  expect(audit(root, data)).toContain('Stale asset a.PNG')
})

it('requires an explicit hash update and separately checks generated credits', () => {
  run(root, 'credits', [])
  run(root, 'check', [])
  writeFileSync(image, 'replacement')
  expect(() => run(root, 'check', [])).toThrow(/Content changed/)
  expect(() => run(root, 'credits', [])).toThrow(/Content changed/)
  expect(() => run(root, 'register', [])).toThrow(/one repository-relative/)
  run(root, 'register', ['a.PNG'])
  data = JSON.parse(readFileSync(manifest, 'utf8'))
  expect(data.assets[0].sha256).toEqual(digest(image))
  data.sources[0].credit = 'Revised credit'
  save()
  expect(() => run(root, 'check', [])).toThrow(/Stale CREDITS/)
  run(root, 'credits', [])
  run(root, 'check', [])
})

it.each([
  ['missing creator', (s) => delete s.creator],
  ['empty credit', (s) => (s.credit = '  ')],
  ['placeholder', (s) => (s.credit = 'TODO')],
  ['unknown rights', (s) => (s.rights = 'made-up')],
  ['malformed URL', (s) => (s.url = 'https://bad')],
  ['non-HTTPS URL', (s) => (s.url = 'file:///local')],
  ['inconsistent origin', (s) => (s.rights = 'NASA')],
])('rejects %s', (_, change) => {
  change(data.sources[0])
  expect(audit(root, data).length).toBeGreaterThan(0)
})
it('checks processing details, generators, duplicate records and source references', () => {
  const asset = data.assets[0]
  asset.origin = 'derived'
  expect(audit(root, data).join()).toMatch(/modifications/)
  asset.modifications = 'Cropped'
  asset.generatedBy = 'missing.mjs'
  asset.sources = ['absent']
  data.assets.push(asset)
  data.sources.push(data.sources[0])
  const errors = audit(root, data).join()
  for (const message of ['missing generator', 'Duplicate asset', 'Duplicate source', 'missing source', 'Unused source'])
    expect(errors).toContain(message)
})
