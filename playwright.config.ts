import path from 'node:path'
import { fileURLToPath } from 'node:url'

import { defineConfig, devices } from '@playwright/test'

const __filename = fileURLToPath(import.meta.url)
const __dirname = path.dirname(__filename)

const PORT = 4173
const BASE_URL = `http://127.0.0.1:${PORT}`

// On macOS, Chromium needs the ANGLE backend to create a WebGL context.
const CHROMIUM_LAUNCH_ARGS = [
  process.platform === 'darwin' ? '--use-angle=swiftshader' : '--use-gl=swiftshader',
  '--disable-dev-shm-usage',
]
// Preserve deterministic x64 CI snapshots. Disabling the GPU can drop textures on ARM64.
if (process.platform !== 'darwin' && process.arch !== 'arm64') CHROMIUM_LAUNCH_ARGS.push('--disable-gpu')

// Keep the Chromium project name stable so shards share the same screenshot baselines.
// Unclassified files run with Sol, including future specs Playwright discovers.
const dedicated: Record<string, string[]> = {
  'trappist-1': ['**/trappist-1-*.spec.ts'],
  'kepler-47': ['**/kepler-47-*.spec.ts'],
  shared: ['**/star-atlas.spec.ts', '**/selection-research.spec.ts', '**/star-postprocessing.spec.ts'],
}

function shardFilter(shard: string | undefined) {
  if (!shard) return {}
  if (shard === 'sol') return { testIgnore: Object.values(dedicated).flat() }
  if (!Object.hasOwn(dedicated, shard)) throw new Error(`Unknown ORRERY_E2E_SHARD: ${shard}`)
  return { testMatch: dedicated[shard] }
}

export default defineConfig({
  ...shardFilter(process.env.ORRERY_E2E_SHARD),
  testDir: 'e2e',
  timeout: 60_000,
  expect: {
    timeout: 10_000,
  },
  fullyParallel: true,
  forbidOnly: !!process.env.CI,
  retries: process.env.CI ? 2 : 0,
  workers: process.env.CI ? 1 : undefined,

  outputDir: path.join(__dirname, 'playwright-report', 'test-results'),
  reporter: process.env.CI
    ? [['list']]
    : [['list'], ['html', { outputFolder: path.join(__dirname, 'playwright-report', 'html'), open: 'never' }]],

  use: {
    baseURL: BASE_URL,
    trace: 'retain-on-failure',
    screenshot: 'only-on-failure',
    // video: 'retain-on-failure',
  },

  webServer: {
    command: `pnpm dev --port ${PORT} --strictPort --host 127.0.0.1`,
    cwd: __dirname,
    url: `${BASE_URL}/`,
    reuseExistingServer: !process.env.CI,
    timeout: 120_000,
  },

  projects: [
    {
      name: 'chromium',
      use: {
        ...devices['Desktop Chrome'],
        launchOptions: {
          args: CHROMIUM_LAUNCH_ARGS,
        },
      },
    },
  ],
})
