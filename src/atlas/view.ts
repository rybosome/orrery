import type { Point, System } from './systems'

/** Light-years across the shorter viewport dimension. */
export type View = Point & { span: number }
export const nearby = 55
export const galaxy = 116000
export const centerDistance = 26490
export const step = Math.log(1.58)

/** Constrain a value to a closed interval. */
export function clamp(n: number, a: number, b: number) {
  return Math.min(b, Math.max(a, n))
}

/** A continuous fade, with zero slope at either endpoint. */
export function fade(a: number, b: number, n: number) {
  const t = clamp((n - a) / (b - a), 0, 1)
  return t * t * (3 - 2 * t)
}

/** Start at the active system and converge on the same Galactic center from either scene. */
export function overview(home: System, span = nearby): View {
  const local = 1 - fade(nearby, 600, span)
  const disk = fade(5700, 109000, span) ** 0.72
  return { span, x: home.x * local, y: home.y * local - centerDistance * disk }
}

/** Bound empty space at the catalog and galaxy edges. */
export function pan(view: View, dx: number, dy: number): View {
  let x = view.x + dx,
    y = view.y + dy
  const radius = Math.hypot(x, y)
  const limit = 650 + view.span * 1.65
  if (radius > limit) {
    x *= limit / radius
    y *= limit / radius
  }
  const galacticRadius = Math.hypot(x, y + centerDistance)
  const edge = 55500 + view.span * 0.09
  if (galacticRadius > edge) {
    x *= edge / galacticRadius
    y = ((y + centerDistance) * edge) / galacticRadius - centerDistance
  }
  return { span: view.span, x, y }
}

/** Return null at the local limit of detail away from the solar neighborhood. */
export function zoom(home: System, view: View, delta: number, focus?: Point): View | null {
  const span = clamp(view.span * Math.exp(delta), 4, galaxy)
  // Below the opening scale, zoom into the point under the pointer.
  // Its offset is expressed in fractions of the shorter viewport dimension.
  if (focus && delta < 0 && span < nearby) {
    const deltaSpan = Math.min(view.span, nearby) - span
    return pan({ ...view, span }, focus.x * deltaSpan, focus.y * deltaSpan)
  }
  const start = overview(home, view.span),
    end = overview(home, span)
  const dx = view.x - start.x,
    dy = view.y - start.y
  // Once panned far from the solar path, hold the point at the middle of the chart.
  if (delta < 0 && Math.hypot(dx, dy) > view.span * 0.12) {
    if (Math.hypot(view.x, view.y) > 650 + span * 1.65 && span < 18000) return null
    return { ...view, span }
  }
  const keep = delta > 0 ? 1 - fade(2000, galaxy, span) : Math.min(1, span / view.span)
  return pan(end, dx * keep, dy * keep)
}

/** Use one interpretation for the entire wheel gesture, even for diagonal trackpad deltas. */
export function wheelZoom(event: Pick<WheelEvent, 'deltaY' | 'deltaMode' | 'ctrlKey'>): number {
  const lines = event.deltaMode === 1 ? 16 : event.deltaMode === 2 ? 250 : 1
  return clamp(event.deltaY * lines * (event.ctrlKey ? 0.012 : 0.0039), -0.5, 0.5)
}
