// Check Playwright's actual collection, including nested suites and project IDs.
// --list needs neither a Chromium install nor a running dev server.
import { execFileSync } from 'node:child_process'
import { createRequire } from 'node:module'
import assert from 'node:assert/strict'

const cli = createRequire(import.meta.url).resolve('@playwright/test/cli')

function collect(shard) {
  const output = execFileSync(process.execPath, [cli, 'test', '--list', '--reporter=json'], {
    env: { ...process.env, ORRERY_E2E_SHARD: shard },
    encoding: 'utf8',
  })
  function ids(suite) {
    const tests = suite.specs.flatMap((spec) =>
      spec.tests.map((test) => `${test.projectId} ${spec.id} ${spec.file} ${spec.title}`),
    )
    return tests.concat((suite.suites ?? []).flatMap(ids))
  }
  const tests = JSON.parse(output).suites.flatMap(ids)
  assert.ok(tests.length, `No tests collected for ${shard || 'full suite'}`)
  console.log(`${shard || 'full suite'}: ${tests.length} tests`)
  return tests
}

const all = collect('')
const partition = ['sol', 'trappist-1', 'kepler-47', 'shared'].flatMap(collect)
assert.deepEqual(partition.sort(), all.sort(), 'Shard membership differs from the full Playwright suite')
