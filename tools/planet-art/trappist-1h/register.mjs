/* global process */
// Align the approved disk, Cycles and material shots at one diameter using area averages in linear light.
import { join, resolve } from 'node:path'
import assert from 'node:assert/strict'
import fs from 'node:fs'
import { PNG } from 'pngjs'
const [cycles, orrery, out] = process.argv.slice(2)
const approved = resolve(import.meta.dirname, '../../../docs/planet-art/trappist-1h/approved/M1d.png')
const read = (name) => PNG.sync.read(fs.readFileSync(name))
const save = (name, pic) =>
  fs.writeFileSync(
    join(out, name + '.png'),
    PNG.sync.write(pic, { colorType: 2, bgColor: { red: 0, green: 0, blue: 0 } }),
  )
const board = (w, h) => new PNG({ width: w, height: h })
const decode = Array.from({ length: 256 }, (_, i) => (i < 11 ? i / 3294.6 : ((i / 255 + 0.055) / 1.055) ** 2.4))
const encode = (v) => Math.round(Math.min(255, 255 * (v < 0.0031308 ? 12.92 * v : 1.055 * v ** (1 / 2.4) - 0.055)))
function place(out, entry, X, Y, D) {
  const {
      pic: { width: w, height: h, data: p },
      cx,
      cy,
      d,
      dx = d,
    } = entry,
    k = d / D,
    kx = dx / D
  const x0 = Math.max(0, Math.floor(X - 0.526 * D)),
    x1 = Math.min(out.width, Math.ceil(X + 0.526 * D))
  const y0 = Math.max(0, Math.floor(Y - 0.526 * D)),
    y1 = Math.min(out.height, Math.ceil(Y + 0.526 * D))
  for (let y = y0; y < y1; y++)
    for (let x = x0; x < x1; x++) {
      const u = (x - X) * kx + cx,
        v = (y - Y) * k + cy
      let r = 0,
        g = 0,
        b = 0
      for (let j = Math.max(0, Math.floor(v)); j < Math.min(h, v + k); j++) {
        const dy = Math.min(j + 1, v + k) - Math.max(j, v)
        for (let i = Math.max(0, Math.floor(u)); i < Math.min(w, u + kx); i++) {
          const f = (dy * (Math.min(i + 1, u + kx) - Math.max(i, u))) / (kx * k),
            a = 4 * (j * w + i)
          r += f * decode[p[a]]
          g += f * decode[p[a + 1]]
          b += f * decode[p[a + 2]]
        }
      }
      let i = (y * out.width + x) * 4
      out.data[i] = encode(r)
      out.data[i + 1] = encode(g)
      out.data[i + 2] = encode(b)
      out.data[i + 3] = 255
    }
}

fs.mkdirSync(out)
for (const [key, path] of Object.entries({ M1d: approved, cycles, orrery })) {
  const pic = read(path),
    original = key === 'M1d'
  assert.equal(pic.width, pic.height)
  const entry = {
    pic,
    cx: original ? 627.394 : pic.width / 2,
    cy: original ? 628.197 : pic.height / 2,
    d: original ? 1140.778 : pic.width * 0.91,
  }
  const target = board(1254, 1254)
  place(target, entry, 627.394, 628.197, 1140.778)
  save(key, target)
}
