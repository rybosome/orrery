import { useLayoutEffect, useRef, type MouseEventHandler, type RefObject } from 'react'
import { clamp } from './view'
import { buildScenePath } from '../scenes/sceneRoute'
import { GuideIcon } from '../ui/GuideIcon'
import type { SurveyRequest } from '../ui/systemSurvey/SystemSurvey'
import { route, type Point, type System, type Target } from './systems'

export type Anchor = RefObject<Point | null>
export type OpenSurvey = (scene: SurveyRequest['scene']) => void

/** The collapsed controls run along the bottom of a phone screen. */
export function skyFloor(root: HTMLElement, height: number) {
  const controls = root.closest('.scene')?.querySelector<HTMLElement>('.sceneOverlayCollapsed')
  return controls && controls.offsetTop > height / 2 ? controls.offsetTop : height
}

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
  const bottom = atlas ? (besideRuler ? 9 : rulerSpace) : h - skyFloor(root, h) + 9
  const roomAbove = y - height - 9
  const roomBelow = h - y - height - bottom
  const below = roomAbove < 16 ? roomBelow > roomAbove : y > h / 2 && roomBelow >= 14
  root.classList.toggle('below', below)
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
  home,
  anchor,
  onClose,
  onCenter,
  onSystemSurvey,
}: {
  target: Target
  home: System
  anchor: Anchor
  onClose: MouseEventHandler<HTMLButtonElement>
  onCenter?: () => void
  onSystemSurvey: OpenSurvey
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
  const surveyScene = system && target.scene !== 'sol' ? target.scene : null
  const title = system ? target.title : target.name
  return (
    <div className="chartCallout" ref={root}>
      <svg aria-hidden="true">
        <polyline className="labelLeader" />
      </svg>
      <section className={system ? 'panel systemStop' : 'panel'} aria-label={title}>
        <div className="chartCalloutHead">
          <strong>{title}</strong>
          {here ? (
            <span className="chartShortDistance">Current system</span>
          ) : system ? (
            <span className="chartShortDistance" title={separation + ' light-years away'}>
              <span aria-hidden="true">{separation} ly</span>
              <span className="sr-only">{separation} light-years away</span>
            </span>
          ) : null}
          <button type="button" className="btn" aria-label="Close details" onClick={onClose}>
            ×
          </button>
        </div>
        {system ? (
          <>
            <p className="systemDescription">{target.description}</p>
            {(surveyScene || !here) && (
              <div className="surveyActions">
                {surveyScene && (
                  <button
                    type="button"
                    aria-haspopup="dialog"
                    onClick={(event) => {
                      event.currentTarget.focus({ preventScroll: true })
                      onSystemSurvey(surveyScene)
                    }}
                  >
                    <GuideIcon /> System survey
                  </button>
                )}
                {!here && (
                  <a
                    className="btn"
                    href={buildScenePath(target.scene, import.meta.env.BASE_URL)}
                    aria-label={'Travel to ' + target.arrival}
                    title={'Travel to ' + target.arrival}
                  >
                    Travel to {target.arrival.replace(target.name + ' ', '')} <span aria-hidden="true">→</span>
                  </a>
                )}
              </div>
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
