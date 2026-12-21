import { interval } from '../utils/interval.js'
import { kepler, route, sun, trappist, type Target, type System, type Point } from './systems'
import { clamp, fade, centerDistance, type View } from './view'
import { drawLayers } from './layers'
import type { Catalog } from './catalog'

export type Guide = 'rings' | 'grid' | 'off'
export type Pick = Target | 'neighborhood' | 'systems'
type Box = [number, number, number, number]
type Hit = Point & { target: Pick; box?: Box; radius: number }
type Chart = {
  w: number
  h: number
  home: System
  view: View
  guide: Guide
  hover: Pick | null
  selection: Target | null
  catalog: Catalog
}

const tau = 2 * Math.PI
const mint = '#91ffb0'
const colorOfLabel = '#c4f8d6'
const distance = new Intl.NumberFormat('en-US', { maximumFractionDigits: 1 })
const format = (v: number) => distance.format(v || 0)
/** The only warm mark is the route to a different system. */
export function markerColor(point: System, home: System) {
  return point === home ? mint : '#ffbc78'
}

/** Look up labels and glyphs in draw priority order, using CSS pixels. */
export function hitAt(hits: Hit[], x: number, y: number) {
  let best: Pick | null = null,
    min = Infinity
  for (const hit of hits) {
    const b = hit.box
    const d = Math.hypot(x - hit.x, y - hit.y)
    if (b && x >= b[0] && y >= b[1] && x <= b[2] && y <= b[3]) return hit.target
    if (d < hit.radius && d < min) {
      if (typeof hit.target === 'string' || hit.target.kind === 'system') return hit.target
      best = hit.target
      min = d
    }
  }
  return best
}

/** Draw chart guides, labels, and selectable marks in a single coordinate system. */
export function drawChart(ctx: CanvasRenderingContext2D, chart: Chart) {
  const { w, h, home, view, guide, hover, selection, catalog } = chart
  const pp = Math.min(w, h) / view.span
  const project = (p: Point) => ({ x: w / 2 + (p.x - view.x) * pp, y: h / 2 + (p.y - view.y) * pp })
  const hits: Hit[] = []
  const avoid: Box[] = [
    [0, 0, 181, 53],
    [w - 124, 0, w, 53],
    [w - 54, h - 54, w, h],
    [0, h - 49, 145, h],
  ]
  const fits = ([l, t, r, b]: Box) =>
    l > 4 && t > 4 && r < w - 4 && b < h - 4 && !avoid.some((a) => l < a[2] && r > a[0] && t < a[3] && b > a[1])
  const wide = w > 740
  function text(
    value: string,
    x: number,
    y: number,
    color: string,
    size = 11,
    align: CanvasTextAlign = 'left',
    weight = 400,
  ) {
    ctx.font = `${weight} ${size}px Menlo,Consolas,monospace`
    ctx.textAlign = align
    ctx.textBaseline = 'middle'
    ctx.fillStyle = color
    ctx.fillText(value, x, y)
  }
  function line(x: number, y: number, u: number, v: number, color: string) {
    ctx.strokeStyle = color
    ctx.beginPath()
    ctx.moveTo(x, y)
    ctx.lineTo(u, v)
    ctx.stroke()
  }
  function circle(x: number, y: number, r: number, stroke: string, fill?: string) {
    ctx.beginPath()
    ctx.arc(x, y, r, 0, tau)
    if (fill) {
      ctx.fillStyle = fill
      ctx.fill()
    }
    ctx.strokeStyle = stroke
    ctx.stroke()
  }
  function box(x: number, y: number, width: number, height: number, edge: string) {
    ctx.fillStyle = '#081714f2'
    ctx.fillRect(x, y, width, height)
    ctx.strokeStyle = edge
    ctx.strokeRect(x, y, width, height)
  }
  function drawGuides() {
    if (guide === 'off') return
    const { x, y } = project(home)
    const step = interval((wide ? 158 : 118) / pp),
      gap = pp * step
    ctx.save()
    ctx.globalAlpha = 1 - 0.44 * fade(1400, 46000, view.span)
    if (guide === 'grid') {
      for (let i = Math.ceil(-x / gap); x + i * gap < w; i++) {
        const u = x + i * gap
        line(u, 0, u, h, i ? '#80dcb326' : '#94ebce57')
        if (u > 190 && u < w - 155) text(format(i * step), u + 4, 13, '#85c7ae', 10)
        for (let j = Math.ceil(-y / gap); y + j * gap < h; j++) {
          const v = y + j * gap
          line(u - 2, v, u + 2, v, '#9bf6cd55')
          line(u, v - 2, u, v + 2, '#9bf6cd55')
        }
      }
      for (let j = Math.ceil(-y / gap); y + j * gap < h; j++) {
        const v = y + j * gap
        line(0, v, w, v, j ? '#80dcb326' : '#94ebce57')
        if (v > 61 && v < h - 54) text(format(-j * step), 8, v - 7, '#84c9b2', 10)
      }
    } else {
      ctx.setLineDash([3, 4])
      line(0, y, w, y, '#9bdbb634')
      line(x, 0, x, h, '#9bdbb634')
      ctx.setLineDash([])
      const outer = Math.hypot(Math.max(w - x, x), Math.max(h - y, y))
      const inner = Math.hypot(Math.max(-x, x - w, 0), Math.max(-y, y - h, 0))
      const marked = Math.max(2, Math.round((Math.min(w, h) * 0.385) / gap))
      for (let i = Math.max(1, Math.ceil(inner / gap)); i * gap <= outer; i++) {
        const r = i * gap
        circle(x, y, r, i === marked ? '#8df4c45c' : '#73ddb62d')
        if (i === marked) {
          ctx.beginPath()
          for (let j = 0; j < 180; j++) {
            const t = (tau * j) / 180,
              c = Math.cos(t),
              s = Math.sin(t),
              len = j % 5 ? 3 : 7
            ctx.moveTo(x + c * r, y + s * r)
            ctx.lineTo(x + c * (r - len), y + s * (r - len))
          }
          ctx.strokeStyle = '#9aeac064'
          ctx.stroke()
        }
        const u = x + 0.38 * r,
          v = y - 0.924 * r
        const area: Box = [u - 32, v - 9, u + 32, v + 9]
        if (v > 49 && v < h - 50 && fits(area) && (view.span < 4200 || i % 2 === 0)) {
          ctx.fillStyle = '#051516ed'
          ctx.fillRect(u - 32, v - 7, 64, 14)
          text(format(step * i) + ' ly', u, v, '#97ceb4', 10, 'center')
          avoid.push(area)
        }
      }
    }
    ctx.restore()
  }

  function systemMark(system: System, opacity: number) {
    const { x, y } = project(system)
    if (x < 0 || y < 0 || x > w || y > h) return
    const color = markerColor(system, home)
    const active = selection === system || hover === system
    const r = wide ? 5.7 : 4.5
    ctx.save()
    ctx.globalAlpha = opacity
    const g = ctx.createRadialGradient(x, y, 0, x, y, r * 7)
    g.addColorStop(0, color + '68')
    g.addColorStop(0.32, color + '20')
    g.addColorStop(1, color + '00')
    ctx.fillStyle = g
    ctx.fillRect(x - r * 7, y - r * 7, r * 14, r * 14)
    circle(x, y, r * 2.5, color + 'ad')
    circle(x, y, r, '#ffffffa6', color)
    for (let i = 0; i < 4; i++) {
      const a = Math.cos((i * tau) / 4) * r,
        b = Math.sin((i * tau) / 4) * r
      line(x + a * 1.6, y + b * 1.6, x + a * 3.5, y + b * 3.5, color + 'c0')
    }
    if (active) {
      ctx.setLineDash([5, 4])
      circle(x, y, r * 4.15, color)
      ctx.setLineDash([])
    }
    if (selection === system) {
      ctx.restore()
      avoid.push([x - 25, y - 25, x + 25, y + 25])
      hits.push({ target: system, x, y, radius: 19 })
      return
    }
    const tag = system === home ? 'YOU ARE HERE' : system.planets + ' PLANETS'
    const font = wide ? 16 : 13
    const width = Math.max(tag.length * 6, system.name.length * font * 0.61) + 6
    const sign = system.x < 0 ? -1 : 1
    const offset = wide ? 29 : 23
    let left = sign === -1 ? x - width - offset : x + offset,
      top = y - 19
    const vertical = left < 6 || left + width > w - 6 || view.span > 95
    if (vertical) {
      left = clamp(x - width / 2, 8, w - width - 8)
      top = sign < 0 ? y - 57 : y + 21
      if (top < 8) top = y + 21
      if (top + 40 > h) top = y - 57
    }
    const align = vertical ? 'center' : sign < 0 ? 'right' : 'left'
    const tx = vertical ? left + width / 2 : sign < 0 ? left + width : left
    ctx.shadowColor = '#000'
    ctx.shadowBlur = 4
    text(system.name, tx, top + 10, colorOfLabel, font, align, 650)
    text(tag, tx, top + 28, '#a0d4b4', 10, align)
    ctx.restore()
    const area: Box = [left - 4, top - 3, left + width + 4, top + 40]
    avoid.push(area, [x - 21, y - 23, x + 21, y + 22])
    if (opacity > 0.45) hits.push({ target: system, x, y, radius: 19, box: area })
  }

  function routeDistances(a: Point, b: Point, length: number, target: System) {
    const { projected, label } = route(home, target)
    const half = projected > 1000 ? 53 : 43
    const midX = (a.x + b.x) / 2,
      midY = (a.y + b.y) / 2
    // Short routes need room for both markers. Place the readings on the
    // opposite side of the line from the destination's label or travel card.
    const side = length >= 144 ? 0 : a.x > b.x ? 1 : -1
    const x = clamp(midX - side * Math.max(18, 94 - Math.abs(a.x - b.x) / 2), half + 5, w - half - 5)
    const y = midY + side * 52
    if (midX < 0 || midX > w || y < 54 || y > h - 52) return
    if (side) line(midX, midY, x, y, '#77bf97')
    box(x - half, y - 18, 2 * half, 36, '#45775f')
    text('MAP', x - half + 8, y - 7, '#97ceb4', 10)
    text(
      `${format(projected > 1000 ? Math.round(projected) : projected)} ly`,
      x + half - 8,
      y - 7,
      colorOfLabel,
      11,
      'right',
    )
    text('3D', x - half + 8, y + 7, '#97ceb4', 10)
    text(`${label} ly`, x + half - 8, y + 7, colorOfLabel, 11, 'right')
    avoid.push([x - half - 4, y - 22, x + half + 4, y + 22])
  }

  function routes() {
    const a = project(sun),
      b = project(trappist)
    const focus = selection ?? hover
    const target = focus && typeof focus !== 'string' && focus.kind === 'system' && focus !== home ? focus : null
    if (target) {
      const start = project(home),
        end = project(target)
      ctx.setLineDash([3, 5])
      line(start.x, start.y, end.x, end.y, '#9eedbcbd')
      ctx.setLineDash([])
      routeDistances(start, end, Math.hypot(start.x - end.x, start.y - end.y), target)
    }
    // Kepler-47 has its own mark when the two nearby systems merge.
    const regionSize = Math.hypot(kepler.x, kepler.y) * pp
    const regional = fade(28, 60, regionSize)
    if (regional > 0) systemMark(kepler, regional)
    const split = fade(18, 36, Math.hypot(a.x - b.x, a.y - b.y))
    if (split > 0) {
      systemMark(sun, split)
      systemMark(trappist, split)
    }
    // Resolve the specific endpoint of a long trip even at regional scale.
    if (target && split === 0 && regional > 0.5) {
      systemMark(home === kepler ? target : home, 1)
      return
    }
    if (split === 1 || a.x < 0 || a.y < 0 || a.x > w || a.y > h) return
    const { x, y } = a
    const width = wide ? 152 : 126
    const groupColor = home === kepler && regional > 0.5 ? '#ffbc78' : mint
    const height = 28
    const left = clamp(x + 24, 8, w - width - 55)
    const top = y > h - height - 62 ? y - height - 22 : y + 22
    ctx.save()
    ctx.globalAlpha = 1 - split
    circle(x, y, 16, groupColor + '79')
    circle(x, y, 10, groupColor, '#051815ab')
    circle(x, y, 3, groupColor, groupColor)
    line(x, y + (top > y ? 10 : -10), left + 10, top > y ? top : top + height, groupColor)
    box(left, top, width, height, typeof hover === 'string' ? mint : '#5c997d')
    text(
      regional <= 0.5 ? 'All systems' : wide ? 'Solar neighborhood' : 'Sol + TRAPPIST-1',
      left + width / 2,
      top + height / 2,
      groupColor,
      wide ? 12 : 11,
      'center',
      600,
    )
    ctx.restore()
    const area: Box = [left, top, left + width, top + height]
    avoid.push(area, [x - 16, y - 16, x + 16, y + 16])
    if (split < 0.55) hits.push({ target: regional <= 0.5 ? 'systems' : 'neighborhood', x, y, radius: 19, box: area })
  }
  function landmarks() {
    const { x, y } = project({ x: 0, y: -centerDistance })
    if (x > 18 && x < w - 15 && y > 38 && y < h - 12) {
      circle(x, y, 5, '#e1fff4', '#04161070')
      const left = clamp(x - 141, 8, w - 132),
        top = y < 95 ? y + 25 : y - 46
      line(x - 4, y + (top > y ? 4 : -4), left + 104, top > y ? top : top + 22, '#e0fff2dc')
      box(left, top, 116, 22, '#7eb59d60')
      text('Galactic center', left + 58, top + 11, '#e2fff5', 11, 'center')
      avoid.push([left - 5, top - 7, left + 120, top + 31])
    }
    if (view.span < 6500 || (Math.min(w, h) < 450 && view.span > 60000)) return
    const arms: [string, number, number, number][] = [
      ['ORION ARM', -5750, 1400, 0.41],
      ['PERSEUS ARM', -21200, -2500, 0.93],
      ['SAGITTARIUS ARM', 18300, -7900, -0.56],
      ['OUTER ARM', -30800, -3400, 0.97],
    ]
    for (const [name, x, y, rot] of arms) {
      const { x: u, y: v } = project({ x, y })
      const area: Box = [u - 57, v - 22, u + 57, v + 22]
      if (!fits(area)) continue
      avoid.push(area)
      ctx.save()
      ctx.translate(u, v)
      ctx.rotate(rot)
      ctx.shadowColor = '#000'
      ctx.shadowBlur = 4
      ctx.globalAlpha = fade(6500, 25000, view.span) * 0.88
      text(name.split('').join(' '), 0, 0, '#c7e4d9', 10, 'center')
      ctx.restore()
    }
  }

  ctx.fillStyle = '#040f10'
  ctx.fillRect(0, 0, w, h)
  const references = drawLayers(ctx, catalog, view, w, h, pp)
  drawGuides()
  routes()
  landmarks()

  const candidates = references.filter(({ point, x, y }) => {
    hits.push({ target: point, x, y, radius: point.kind === 'cluster' ? 9 : 5 })
    return point === hover || point === selection || (point.named && (point.kind === 'cluster' || point.weight < 5))
  })
  if (selection && selection.kind !== 'system' && !candidates.some(({ point }) => point === selection)) {
    candidates.push({ point: selection, ...project(selection), alpha: 1, priority: Infinity })
  }
  candidates.sort((a, b) => b.priority - a.priority)
  let remaining = clamp(Math.round((w * h) / 55000), 4, 22)
  for (const { point, x, y, alpha } of candidates) {
    const strong = point === hover || point === selection,
      cluster = point.kind === 'cluster'
    if (!strong && remaining <= 0) continue
    const size = wide ? 11 : 10,
      width = point.name.length * size * 0.61 + 10
    if (strong || (cluster && fits([x - 4, y - 4, x + 4, y + 4])))
      circle(x, y, strong ? 7 : 4, strong ? '#dfffea' : '#70cfad93')
    let left = x + 8
    if (!fits([left - 4, y - 10, left + width, y + 10])) left = x - 9 - width
    const area: Box = [left - 4, y - 10, left + width, y + 10]
    if (!fits(area)) continue
    ctx.globalAlpha = Math.min(1, alpha * 1.6)
    if (strong || (cluster && view.span >= 2000)) box(left - 3, y - 8, width, 16, '#13372b')
    text(point.name, left, y, strong ? '#e2ffed' : cluster ? '#bce6cf' : '#95c5b0', size)
    ctx.globalAlpha = 1
    hits.push({ target: point, x, y, radius: 6, box: area })
    avoid.push(area)
    remaining--
  }
  const region =
    view.span > 32000
      ? 'Milky Way'
      : view.span > 1800
        ? 'Orion Arm'
        : view.span > 360
          ? 'Local clusters'
          : 'Solar neighborhood'
  // On a short pane, leave the upper corner free for the selection panel.
  const anchor = selection ? project(selection) : null
  if (!anchor || wide || h > 520 || anchor.y > h / 2) {
    ctx.fillStyle = '#041111a6'
    ctx.fillRect(9, 10, wide ? 167 : 144, 36)
    text(region.toUpperCase(), 14, 19, '#b8e4c8', wide ? 12 : 11, 'left', 600)
    text(`${format(w / pp)} × ${format(h / pp)} ly`, 14, 36, '#9dcbb4', 10)
  }
  const ruler = interval(95 / pp),
    end = 15 + ruler * pp
  ctx.save()
  ctx.shadowColor = '#000'
  ctx.shadowBlur = 3
  text(format(ruler) + ' ly', 15, h - 28, colorOfLabel, 11)
  line(15, h - 14, end, h - 14, colorOfLabel)
  line(15, h - 19, 15, h - 14, colorOfLabel)
  line(end, h - 19, end, h - 14, colorOfLabel)
  ctx.restore()
  return { hits, anchor, region }
}
