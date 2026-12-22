import { useLayoutEffect, useRef, type MouseEventHandler, type RefObject } from 'react'
import { clamp } from './view'
import { buildScenePath } from '../scenes/sceneRoute'
import { route, type Point, type System, type Target } from './systems'

export type Anchor = RefObject<Point | null>

/** Position a label and its two-segment leader inside the chart or sky viewport. */
export function placeCallout(root: HTMLElement, point: Point | null) {
  const panel = root.querySelector('section')!
  const leader = root.querySelector('polyline')!
  const w = root.clientWidth,
    h = root.clientHeight
  if (!point || point.x < 0 || point.y < 0 || point.x > w || point.y > h) {
    root.style.visibility = 'hidden'
    return
  }
  root.style.visibility = 'visible'
  const { x, y } = point
  const width = panel.offsetWidth,
    height = panel.offsetHeight
  // Prefer the outside of the pair. Keep the ruler and zoom controls usable.
  const right = x > w / 2
  const atlas = !!root.closest('.atlasMap')
  // A landscape pane has space for a card beside the ruler.
  const besideRuler = atlas && right && w - width >= 170 && h < 350
  // A single-row action fits below the return marker and above the scale.
  const rulerSpace = height <= 44 ? 36 : 44
  const bottom = atlas && !besideRuler ? rulerSpace : 9
  const roomAbove = y - height - 9
  const roomBelow = h - y - height - bottom
  const below = roomAbove < 16 ? roomBelow > roomAbove : y > h / 2 && roomBelow >= 14
  const top = clamp(below ? y + 34 : y - height - 34, 9, h - height - bottom)
  const limit = w - width - (atlas && top + height > h - 130 ? 58 : 9)
  const side = right ? x + 46 : x - width - 46
  const minLeft = besideRuler && top + height > h - 39 ? 112 : 9
  const left = clamp(side >= minLeft && side <= limit ? side : x - width / 2, minLeft, limit)
  const ex = clamp(x + (right ? 35 : -35), left + 6, left + width - 6)
  const ey = below ? top : top + height
  const bend = y + (ey - y) * 0.6
  panel.style.transform = `translate(${Math.round(left)}px, ${Math.round(top)}px)`
  leader.setAttribute('points', `${x},${y} ${ex},${bend} ${ex},${ey}`)
}

/** The same anchored destination panel is used on the map and in the live sky. */
export function Callout({
  target,
  companion,
  home,
  anchor,
  onClose,
  onCenter,
}: {
  target: Target
  companion?: System
  home: System
  anchor: Anchor
  onClose: MouseEventHandler<HTMLButtonElement>
  onCenter?: () => void
}) {
  const root = useRef<HTMLDivElement>(null)
  useLayoutEffect(() => {
    const el = root.current!
    const place = () => placeCallout(el, anchor.current)
    place()
    const observer = new ResizeObserver(place)
    observer.observe(el)
    observer.observe(el.querySelector('section')!)
    return () => observer.disconnect()
  }, [target, anchor])
  const system = target.kind === 'system'
  const here = target === home
  const separation = system && route(home, target).label
  return (
    <div className="chartCallout" ref={root}>
      <svg aria-hidden="true">
        <polyline className="labelLeader" />
      </svg>
      <section className="panel" aria-label={companion ? 'Solar neighborhood' : system ? target.title : target.name}>
        <div className="chartCalloutHead">
          <strong>{companion ? 'Solar neighborhood' : system ? target.title : target.name}</strong>
          {system && !here && !companion && <span className="chartShortDistance">{separation} ly</span>}
          <button type="button" className="btn" aria-label="Close details" onClick={onClose}>
            ×
          </button>
        </div>
        {companion && system ? (
          <div className="skyChoices">
            {[target, companion].map((s) => (
              <a key={s.scene} className="btn" href={buildScenePath(s.scene, import.meta.env.BASE_URL)}>
                Travel to {s.arrival} <span aria-hidden="true">{route(home, s).label} ly</span>
              </a>
            ))}
          </div>
        ) : system ? (
          <>
            <div className="chartDistance">{here ? 'Current system' : `${separation} light-years away`}</div>
            <p className="systemDescription">{target.description}</p>
            {!here && (
              <a className="btn" href={buildScenePath(target.scene, import.meta.env.BASE_URL)}>
                Travel to {target.arrival} <span aria-hidden="true">→</span>
              </a>
            )}
          </>
        ) : (
          <>
            <div className="chartDistance">{target.kind === 'cluster' ? 'Star cluster' : 'Reference star'}</div>
            <p>{target.distance.toLocaleString('en-US')} light-years from the Sun</p>
            <button className="btn" type="button" onClick={onCenter}>
              Center on map
            </button>
          </>
        )}
      </section>
    </div>
  )
}
