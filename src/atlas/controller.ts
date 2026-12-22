import { drawChart, hitAt, type Guide, type Pick } from './draw'
import { layers, type Catalog } from './catalog'
import { placeCallout, type Anchor } from './Callout'
import { kepler, sun, type Point, type System, type Target } from './systems'
import { clamp, fade, overview, pan, wheelZoom, zoom, zoomPath, type View } from './view'

type AtlasOptions = {
  canvas: HTMLCanvasElement
  anchor: Anchor
  home: System
  onSelect: (point: Target | null) => void
  report: (message: string) => void
}

/** Manage one atlas viewport. Only selections and discrete toolbar changes enter React. */
export function mountChart({ canvas, anchor, home, onSelect, report }: AtlasOptions) {
  const ctx = canvas.getContext('2d', { alpha: false })!
  const container = canvas.parentElement!
  const reduced = window.matchMedia('(prefers-reduced-motion: reduce)')
  const lifetime = new AbortController()
  const { signal } = lifetime
  let w = 0,
    h = 0,
    frame = 0
  let guide: Guide = 'rings'
  const catalog: Catalog = { stars: [], clusters: [] }
  let hover: Pick | null = null
  let selection: Target | null = null
  let hits: ReturnType<typeof drawChart>['hits'] = []
  let view = overview(home),
    goal = view,
    from = view,
    start = 0,
    duration = 0

  function draw() {
    if (!w || !h) return
    const result = drawChart(ctx, { w, h, guide, catalog, home, view, hover, selection })
    hits = result.hits
    if (canvas.dataset.region !== result.region) canvas.dataset.region = result.region
    anchor.current = result.anchor
    const card = container.querySelector<HTMLElement>('.chartCallout')
    if (card) placeCallout(card, anchor.current)
  }
  function resize() {
    w = canvas.clientWidth
    h = canvas.clientHeight
    const dpr = Math.min(window.devicePixelRatio || 1, 2)
    canvas.width = Math.round(w * dpr)
    canvas.height = Math.round(h * dpr)
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0)
    draw()
  }
  const sizeObserver = new ResizeObserver(resize)
  sizeObserver.observe(canvas)
  resize()
  for (const load of layers) {
    load()
      .then((data) => {
        if (signal.aborted) return
        Object.assign(catalog, data)
        draw()
      })
      .catch(() => {
        if (!signal.aborted) report('Some map data is unavailable. Reopen the atlas to retry.')
      })
  }

  function tick(now: number) {
    frame = 0
    const f = duration ? clamp((now - start) / duration, 0, 1) : 1
    if (f === 1) view = goal
    else {
      const t = fade(0, 1, f)
      const span = from.span * (goal.span / from.span) ** t
      // The narrower endpoint determines which local field to follow.
      const path = zoomPath(home, from.span < goal.span ? from : goal)
      const a = overview(path, from.span),
        b = overview(path, goal.span),
        at = overview(path, span)
      view = {
        span,
        x: at.x + (from.x - a.x) * (1 - t) + (goal.x - b.x) * t,
        y: at.y + (from.y - a.y) * (1 - t) + (goal.y - b.y) * t,
      }
      frame = requestAnimationFrame(tick)
    }
    draw()
  }
  function move(next: View, ms = 0) {
    hover = null
    canvas.style.cursor = ''
    from = view
    goal = next
    start = performance.now()
    duration = reduced.matches ? 0 : ms
    if (!duration) view = goal
    if (!frame) frame = requestAnimationFrame(tick)
  }
  function select(target: Target | null) {
    selection = target
    anchor.current = null
    onSelect(target)
    draw()
  }
  function fit() {
    select(null)
    move(overview(home), clamp(Math.abs(Math.log(view.span / overview(home).span)) * 215, 260, 1600))
  }
  function magnify(amount: number, immediate = false, pointer?: Point) {
    if (!amount) return
    const unit = Math.min(w, h)
    const focus = pointer && unit ? { x: (pointer.x - w / 2) / unit, y: (pointer.y - h / 2) / unit } : undefined
    const next = zoom(home, goal, amount, focus)
    if (!next) {
      report('Local detail ends here. Open zoom controls and select the target to return.')
      return
    }
    if (selection) select(null)
    move(next, immediate ? 0 : 130)
  }
  function drag(dx: number, dy: number) {
    if (selection) select(null)
    const ly = view.span / Math.min(w, h)
    move(pan(view, -dx * ly, -dy * ly))
  }
  function center(target: Target) {
    if (target.kind === 'system') {
      move(overview(target === kepler ? kepler : home), 490)
      return
    }
    const span = target.kind === 'cluster' ? clamp(target.distance * 0.5, 470, 12500) : clamp(view.span / 2, 12, 150)
    move({ x: target.x, y: target.y, span }, 490)
  }
  function coords(e: MouseEvent) {
    const rect = canvas.getBoundingClientRect()
    return { x: e.clientX - rect.left, y: e.clientY - rect.top }
  }
  const pointers = new Map<number, Point>()
  const pinchPair = () => {
    const [a, b] = pointers.values()
    return { distance: Math.hypot(a.x - b.x, a.y - b.y), midpoint: { x: (a.x + b.x) / 2, y: (a.y + b.y) / 2 } }
  }
  let down: Pick | null = null
  let origin: Point = { x: 0, y: 0 }
  let dragged = false,
    pinch = 0
  canvas.addEventListener(
    'pointerdown',
    (e) => {
      if (e.button !== 0) return
      canvas.setPointerCapture(e.pointerId)
      canvas.focus({ preventScroll: true })
      move(view)
      origin = coords(e)
      pointers.set(e.pointerId, origin)
      down = hitAt(hits, origin.x, origin.y)
      dragged = pointers.size > 1
      if (pointers.size === 2) pinch = pinchPair().distance
    },
    { signal },
  )
  canvas.addEventListener(
    'pointermove',
    (e) => {
      const p = coords(e),
        last = pointers.get(e.pointerId)
      if (!last) {
        if (e.pointerType === 'touch') return
        const next = hitAt(hits, p.x, p.y)
        if (next !== hover) {
          hover = next
          canvas.style.cursor = hover ? 'pointer' : ''
          if (!frame) frame = requestAnimationFrame(tick)
        }
        return
      }
      pointers.set(e.pointerId, p)
      if (pointers.size === 2) {
        const { distance, midpoint } = pinchPair()
        if (pinch > 1 && distance > 1) magnify(Math.log(pinch / distance), true, midpoint)
        pinch = distance
        return
      }
      if (pointers.size !== 1) return
      if (Math.hypot(p.x - origin.x, p.y - origin.y) > 4) dragged = true
      if (dragged) {
        drag(p.x - last.x, p.y - last.y)
        canvas.style.cursor = 'grabbing'
      }
    },
    { signal },
  )
  canvas.addEventListener(
    'pointerup',
    (e) => {
      if (!pointers.delete(e.pointerId)) return
      canvas.style.cursor = ''
      if (!dragged) {
        if (down === 'systems') {
          select(null)
          move(overview(kepler), 720)
        } else if (down === 'neighborhood') {
          select(null)
          move(overview(home === kepler ? sun : home), 720)
        } else select(down)
      }
    },
    { signal },
  )
  canvas.addEventListener(
    'lostpointercapture',
    (e) => {
      pointers.delete(e.pointerId)
    },
    { signal },
  )
  canvas.addEventListener(
    'pointerleave',
    () => {
      if (hover) {
        hover = null
        draw()
      }
    },
    { signal },
  )

  // All vertical wheel deltas zoom. Horizontal noise cannot flip the same
  // gesture to panning. Safari desktop sends its own pinch events.
  let safariScale = 0,
    lastWheel = -Infinity
  canvas.addEventListener(
    'wheel',
    (e) => {
      e.preventDefault()
      if (safariScale) return
      const continuous = e.timeStamp - lastWheel < 70
      lastWheel = e.timeStamp
      magnify(wheelZoom(e), continuous || e.ctrlKey || (e.deltaMode === 0 && Math.abs(e.deltaY) < 55), coords(e))
    },
    { passive: false, signal },
  )
  for (const name of ['gesturestart', 'gesturechange', 'gestureend']) {
    canvas.addEventListener(
      name,
      (e) => {
        e.preventDefault()
        if (name === 'gestureend') {
          safariScale = 0
          return
        }
        if (pointers.size > 1) return
        const gesture = e as MouseEvent & { scale: number }
        const scale = gesture.scale
        if (name === 'gesturechange' && safariScale && scale > 0)
          magnify(Math.log(safariScale / scale), true, coords(gesture))
        safariScale = scale
      },
      { passive: false, signal },
    )
  }
  return {
    fit,
    drag,
    magnify,
    center,
    select,
    setGuide(value: Guide) {
      guide = value
      draw()
    },
    dispose() {
      lifetime.abort()
      sizeObserver.disconnect()
      cancelAnimationFrame(frame)
    },
  }
}
