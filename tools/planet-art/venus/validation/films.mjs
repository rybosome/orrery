import { spawn } from 'node:child_process'
import { once } from 'node:events'
import { writeFileSync, readFileSync } from 'node:fs'
import { join } from 'node:path'
import { createHash } from 'node:crypto'
import assert from 'node:assert/strict'

export async function films(p, view, benchmark, out, task) {
  const flight = JSON.parse(readFileSync(join(benchmark, 'passage/passage.json')))
  const minute = JSON.parse(readFileSync(join(benchmark, 'motion/minute.json')))
  const rates = JSON.parse(readFileSync(join(benchmark, 'motion/rates.json')))
  const et = 535760153.36768335
  const results = {}
  async function film(key, fps, frames, stills, titles) {
    const [width, height] = frames[0][0].canvas
    await p.setViewportSize({ width, height })
    await p.waitForFunction(
      ([w, h]) => {
        const c = document.querySelector('canvas')
        return c.width === w && c.height === h
      },
      [width, height],
    )
    const pipeline = spawn(
      'ffmpeg',
      [
        '-loglevel',
        'error',
        '-f',
        'image2pipe',
        '-c:v',
        'png',
        '-framerate',
        String(fps),
        '-i',
        'pipe:0',
        '-c:v',
        'libx264',
        '-threads',
        '3',
        '-preset',
        'veryfast',
        '-qp',
        key === 'minute' ? '4' : '12',
        ...(key === 'minute' ? ['-x264-params', 'ipratio=1:pbratio=1:bframes=0:aq-mode=0', '-g', '24'] : []),
        '-pix_fmt',
        'yuv420p',
        '-movflags',
        '+faststart',
        join(out, key + '.mp4'),
      ],
      { stdio: ['pipe', 'ignore', 'inherit'] },
    )
    const done = once(pipeline, 'exit')
    const hashes = []
    try {
      for (const [i, panels] of frames.entries()) {
        const views = panels.map(
          (s) => view(s, { etSec: et + 3600 * s.hours, circulation: s.rigid ? 'rigid' : 'shear' }).params,
        )
        const packed = await p.evaluate(
          ({ views, titles }) => {
            const c = document.querySelector('canvas')
            const plate = document.createElement('canvas')
            plate.width = c.width * views.length
            plate.height = c.height + (titles ? 64 : 0)
            const ctx = plate.getContext('2d', { alpha: false })
            for (const [k, params] of views.entries()) {
              window.planetPreview.setView(params)
              ctx.drawImage(c, c.width * k, 0)
              if (titles) {
                ctx.font = '21px Georgia'
                ctx.fillStyle = '#f5e9d4'
                ctx.textAlign = 'center'
                ctx.fillText(titles[k], c.width * (k + 0.5), c.height + 24)
              }
            }
            return plate.toDataURL().split(',')[1]
          },
          { views, titles },
        )
        const data = Buffer.from(packed, 'base64')
        hashes.push(createHash('sha256').update(data).digest('hex'))
        if (i in stills) writeFileSync(join(out, key + '-' + stills[i] + '.png'), data)
        if (!pipeline.stdin.write(data)) await once(pipeline.stdin, 'drain')
      }
    } finally {
      pipeline.stdin.end()
    }
    const [code] = await done
    assert.equal(code, 0)
    results[key] = { fps, frames: hashes.length, hashes }
    writeFileSync(join(out, 'frames.json'), JSON.stringify(results, null, 2))
    console.log(key, hashes.length)
  }
  if (task === 'films') {
    await film(
      'flight',
      30,
      flight.frames.map((s) => [s]),
      flight.stills,
    )
    await film('rates', 24, rates.frames, { 0: 'start', 72: 'middle', 144: 'end' }, [
      '60×   ·   One minute per second',
      '3,600×   ·   One hour per second',
    ])
    await film(
      'flow',
      24,
      rates.frames.map(([, s]) => [{ ...s, rigid: true }, s]),
      { 0: 'start', 144: 'end' },
      ['Uniform drift   ·   3,600×', 'Latitude shear   ·   3,600×'],
    )
  }
  if (task !== 'minute') {
    const polar = []
    for (let i = 0; i < 270; i++) {
      const t = (1 - Math.cos((Math.PI * i) / 269)) / 2
      const lat = 12.9628 + (89.95 - 12.9628) * t
      const distance = 18117 / 6121.8 - 0.94 * Math.sin(Math.PI * t) + 0.5 * t
      const diameter = 704 + 670 * Math.sin(Math.PI * t) ** 2
      polar.push([{ ...flight.frames[145], lat, rangeKm: distance * 6121.8, diameter }])
    }
    writeFileSync(
      join(out, 'pole.json'),
      JSON.stringify(
        polar.map(([s]) => view(s).params),
        null,
        2,
      ),
    )
    await film('pole', 30, polar, { 0: 'start', 135: 'middle', 269: 'end' })
  }
  if (task !== 'pole') await film('minute', 24, minute.frames, { 0: 'start', 720: 'middle', 1440: 'end' })
}
