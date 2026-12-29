// Digitize planimetric boundaries only. No color, height or lighting samples survive.
const { PNG } = require('pngjs'),
  fs = require('node:fs')
const { width: w, height: h, data: p } = PNG.sync.read(fs.readFileSync(process.argv[2]))
const at = (x, y) => 4 * (x + y * w),
  sat = (x) => Math.min(1, Math.max(0, x))
const raw = new Float32Array(w * h),
  field = raw.slice()
for (let y = 1; y < h - 1; y++)
  for (let x = 1; x < w - 1; x++) {
    const u = (x - 626.738) / 568.403,
      v = (631.062 - y) / 568.403,
      q = 4.3,
      t = (q - Math.sqrt(Math.max(0, 1 - u * u - v * v))) / (1 + (u * u + v * v) / (q * q - 1))
    const mu =
      (q - t) * Math.cos((52 * Math.PI) / 180) + ((u * t) / Math.sqrt(q * q - 1)) * Math.sin((52 * Math.PI) / 180)
    const j = at(x, y),
      r = p[j],
      g = p[j + 1],
      b = p[j + 2]
    // Local rock/snow separation. Typical stone is warmer and less reflective than snow.
    const cutoff = 137 * Math.pow(sat(mu * 0.94 + 0.065), 0.241)
    const value = g + 0.4 * (b - r) - cutoff
    const inBounds =
      u * u + v * v < 0.998 && mu > 0.012 && y < 895 && y > 98 && y < 0.89 * x + 576 && y > 0.51 * x - 142
    raw[y * w + x] = inBounds ? sat(0.5 - value / 52) : 0
  }
const k = [0.07, 0.23, 0.4, 0.23, 0.07]
for (let y = 2; y < h - 2; y++)
  for (let x = 2; x < w - 2; x++) {
    let a = 0
    for (let i = -2; i <= 2; i++) for (let j = -2; j <= 2; j++) a += k[i + 2] * k[j + 2] * raw[(y + j) * w + x + i]
    field[y * w + x] = a - 0.445
  }
const graph = new Map(),
  xy = new Map()
function edge(a, b, c, d) {
  const key = Math.min(a, b) * 2 + (Math.abs(a - b) > 1 ? 1 : 0)
  const t = field[a] / (field[a] - field[b])
  xy.set(key, [(a % w) * (1 - t) + (b % w) * t, Math.floor(a / w) * (1 - t) + Math.floor(b / w) * t])
  return key
}
function join(a, b) {
  for (const [i, j] of [
    [a, b],
    [b, a],
  ]) {
    if (!graph.has(i)) graph.set(i, [])
    graph.get(i).push(j)
  }
}
for (let y = 3; y < h - 4; y++)
  for (let x = 3; x < w - 4; x++) {
    let i = x + w * y,
      a = [i, i + 1, i + 1 + w, i + w],
      v = []
    for (let j = 0; j < 4; j++) {
      let s = a[j],
        t = a[(j + 1) % 4]
      if (field[s] > 0 != field[t] > 0) v.push(edge(s, t))
    }
    if (v.length === 2) join(...v)
    if (v.length === 4) {
      if (field[i] > 0) v.push(v.shift())
      join(v[0], v[1])
      join(v[2], v[3])
    }
  }
function thin(a, s, e, result, tol) {
  let [x, y] = a[s],
    [u, v] = a[e],
    dx = u - x,
    dy = v - y,
    best = tol * tol,
    id = -1
  for (let i = s + 1; i < e; i++) {
    let [xx, yy] = a[i],
      t = sat(((xx - x) * dx + (yy - y) * dy) / (dx * dx + dy * dy || 1)),
      d = (xx - x - t * dx) ** 2 + (yy - y - t * dy) ** 2
    if (d > best) {
      best = d
      id = i
    }
  }
  if (id < 0) result.push(a[s].map((n) => +n.toFixed(3)))
  else {
    thin(a, s, id, result, tol)
    thin(a, id, e, result, tol)
  }
}
let seen = new Set(),
  contours = []
for (let key of graph.keys()) {
  if (seen.has(key)) continue
  let vertices = [],
    k = key
  while (k != null && !seen.has(k)) {
    seen.add(k)
    vertices.push(xy.get(k))
    k = graph.get(k).find((t) => !seen.has(t))
  }
  let area = 0
  vertices.push(vertices[0])
  for (let i = 1; i < vertices.length; i++) {
    let [x, y] = vertices[i - 1],
      [u, v] = vertices[i]
    area += (x * v - y * u) / 2
  }
  area = Math.abs(area)
  if (area < 4) continue
  let out = []
  thin(vertices, 0, vertices.length - 1, out, area > 110 ? 0.97 : 0.52)
  if (out.length >= 3) contours.push({ area: Math.round(area), points: out })
}
contours.sort((a, b) => b.area - a.area)
console.log(
  contours.length,
  contours.reduce((n, t) => n + t.points.length, 0),
)
console.log(contours.slice(0, 12).map((t) => [t.area, t.points.length, t.points[0]]))
fs.writeFileSync(process.argv[3], JSON.stringify(contours) + '\n')
