import { spawn } from 'node:child_process'
import { once } from 'node:events'
import { createInterface } from 'node:readline'
import { fileURLToPath } from 'node:url'
const [port, benchmark, register, out, task, level = 'full'] = process.argv.slice(2)
const flat = process.env.VENUS_FLAT
const files = flat ? ['--albedo', flat + '/weather.png', '--optics', flat + '/optics.png'] : []
const server = spawn(
  process.execPath,
  ['scripts/planet-preview.mjs', '--body', 'VENUS', '--port', port, '--no-open', '--level', level, ...files],
  { stdio: ['ignore', 'pipe', 'inherit'] },
)
try {
  let url
  for await (const line of createInterface({ input: server.stdout })) {
    if (line.startsWith('Planet preview: ')) {
      url = line.split(' ').at(-1)
      break
    }
  }
  if (!url) throw new Error('Preview failed to start')
  const app = spawn(
    process.execPath,
    [fileURLToPath(new URL('web.mjs', import.meta.url)), url, benchmark, register, out, task],
    { stdio: 'inherit' },
  )
  const [code] = await once(app, 'exit')
  process.exitCode = code ?? 1
} finally {
  server.kill('SIGTERM')
}
