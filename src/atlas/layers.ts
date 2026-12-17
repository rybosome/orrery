import { fade, clamp, type View, centerDistance } from './view'
import type { Catalog } from './catalog'
import type { Reference } from './systems'

type Sprite = HTMLCanvasElement
function texture(size: number) {
  const canvas = document.createElement('canvas')
  canvas.width = canvas.height = size
  return canvas
}

function glow(stops: [number, string][]) {
  const canvas = texture(64)
  const ctx = canvas.getContext('2d')!
  const fill = ctx.createRadialGradient(32, 32, 0, 32, 32, 32)
  for (const [offset, color] of stops) fill.addColorStop(offset, color)
  ctx.fillStyle = fill
  ctx.fillRect(0, 0, 64, 64)
  return canvas
}

const pin = glow([
  [0, '#edfff4'],
  [0.14, '#bcffdfbc'],
  [0.3, '#a0f8c12c'],
  [1, '#80faaa00'],
])
const cloud = glow([
  [0, '#c4ffe4'],
  [0.12, '#87ebc2bf'],
  [0.34, '#48bf927e'],
  [0.62, '#47c68823'],
  [1, '#2f955700'],
])
const fieldWidth = 52000

// A qualitative density field. Accumulate at catalog positions once, rather
// than computing thousands of diffuse halos on every wheel event.
let field: Sprite | undefined
function clusterLight(clusters: Reference[]) {
  if (field) return field
  const n = 1024
  field = texture(n)
  const ctx = field.getContext('2d')!
  ctx.globalCompositeOperation = 'lighter'
  for (const p of clusters) {
    const x = n / 2 + (p.x * n) / fieldWidth,
      y = n / 2 + (p.y * n) / fieldWidth
    const lum = clamp((p.weight / 200) ** 0.27, 0.45, 2)
    const radius = 17 * lum
    ctx.globalAlpha = 0.027 * lum
    ctx.drawImage(cloud, x - radius, y - radius, radius * 2, radius * 2)
    ctx.globalAlpha = 0.065 * lum
    ctx.drawImage(cloud, x - radius * 0.23, y - radius * 0.23, radius * 0.46, radius * 0.46)
  }
  return field
}

// Clip the source too. At neighborhood scale the complete disk would be
// millions of pixels wide.
function backdrop(
  ctx: CanvasRenderingContext2D,
  source: CanvasImageSource & { width: number },
  x: number,
  y: number,
  size: number,
  w: number,
  h: number,
  alpha: number,
) {
  if (alpha < 0.001) return
  const a = Math.max(0, x - size / 2),
    b = Math.max(0, y - size / 2)
  const dx = Math.min(w, x + size / 2) - a,
    dy = Math.min(h, y + size / 2) - b
  if (dx <= 0 || dy <= 0) return
  const z = source.width / size
  ctx.globalAlpha = alpha
  ctx.drawImage(source, (a - x + size / 2) * z, (b - y + size / 2) * z, dx * z, dy * z, a, b, dx, dy)
}

export type VisibleReference = { point: Reference; x: number; y: number; alpha: number; priority: number }

/** Draw progressively coarser observations, then the face-on Milky Way. */
export function drawLayers(
  ctx: CanvasRenderingContext2D,
  catalog: Catalog,
  view: View,
  w: number,
  h: number,
  pp: number,
) {
  const span = view.span,
    ox = w / 2 - view.x * pp,
    oy = h / 2 - view.y * pp
  const disk = Math.max(fade(1200, 16000, span), fade(2450, 12500, Math.hypot(view.x, view.y)))
  ctx.save()
  ctx.globalCompositeOperation = 'lighter'
  if (catalog.disk)
    backdrop(
      ctx,
      catalog.disk,
      ox,
      oy - centerDistance * pp,
      130000 * pp,
      w,
      h,
      disk * (0.69 + 0.3 * fade(24000, 85000, span)),
    )
  const diffuse = fade(245, 2600, span) * (1 - fade(3600, 26000, span))
  if (diffuse > 0 && catalog.clusters.length)
    backdrop(ctx, clusterLight(catalog.clusters), ox, oy, fieldWidth * pp, w, h, diffuse * 0.64)
  ctx.globalCompositeOperation = 'source-over'
  const visible: VisibleReference[] = []
  for (const items of [catalog.stars, catalog.clusters]) {
    const cluster = items === catalog.clusters
    const opacity = cluster ? fade(145, 470, span) * (1 - fade(14000, 51000, span)) * 0.72 : 1 - fade(580, 3100, span)
    if (opacity < 0.01) continue
    for (const point of items) {
      const x = ox + point.x * pp,
        y = oy + point.y * pp
      if (x < 0 || x > w || y < 0 || y > h) continue
      // Avoid a false bright knot at the Sun caused by the nearby catalog's higher completeness.
      const depth = Math.sqrt(Math.max(0, point.distance ** 2 - point.x ** 2 - point.y ** 2))
      const dilute = 1 - 0.95 * fade(100, 1350, span) * (1 - fade(0, Math.min(750, 0.42 * span), point.distance))
      const alpha = cluster ? opacity : opacity * dilute * (1 - fade(0.16, 0.8, depth / span))
      if (alpha < 0.02) continue
      const mag = cluster ? 2.7 - Math.log(point.weight / 650) : point.weight
      const radius =
        (cluster
          ? clamp((point.weight / 420) ** 0.31 * 5, 2.7, 11) * clamp(1800 / span, 0.5, 1.42)
          : clamp(6.7 - mag * 0.46, 2.5, 9) * clamp(139 / span, 0.42, 1.3)) * (w > 800 ? 1.2 : 1)
      ctx.globalAlpha = alpha * (cluster ? 0.78 : clamp(1.4 - mag * 0.1, 0.38, 0.99))
      if (cluster) ctx.drawImage(cloud, x - radius * 1.48, y - radius * 1.48, 2.96 * radius, 2.96 * radius)
      if (cluster || radius > 2.8) ctx.drawImage(pin, x - radius, y - radius, 2 * radius, 2 * radius)
      else {
        const d = Math.max(0.65, radius * 0.49)
        ctx.fillStyle = '#b7f6de'
        ctx.fillRect(x - d / 2, y - d / 2, d, d)
      }
      if (point.name && alpha > 0.32 && (cluster || span < 950)) {
        visible.push({ point, x, y, alpha, priority: (cluster ? 5 : 3) - mag })
      }
    }
  }
  ctx.restore()
  return visible
}
