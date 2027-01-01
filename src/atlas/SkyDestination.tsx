import { useEffect, useImperativeHandle, useMemo, useRef, useState, type Ref } from 'react'
import type { Object3D, PerspectiveCamera } from 'three'
import { Callout, placeCallout, skyFloor, type OpenSurvey } from './Callout'
import { projectDestination, route, systems, type Point, type System } from './systems'
import { layoutSkyMarkers, type SkyMarker } from './view'
import './destination.css'

export type SkyHandle = {
  update: (camera: PerspectiveCamera, bodies: readonly Object3D[]) => void
}

/** Project both destinations in the label pass. Keep only one active travel card. */
export function SkyDestination({
  ref,
  home,
  onOpen,
  modalOpen,
  onSystemSurvey,
}: {
  ref: Ref<SkyHandle>
  home: System
  onOpen: () => void
  modalOpen: boolean
  onSystemSurvey: OpenSurvey
}) {
  const paths = useMemo(
    () => systems.filter((s) => s !== home).map((s) => ({ target: s, direction: route(home, s).direction })),
    [home],
  )
  const [active, setActive] = useState<number | null>(null)
  const overlay = useRef<HTMLDivElement>(null)
  const anchor = useRef<Point | null>(null)
  const points = useRef<(SkyMarker | null)[]>([])
  const triggers = useRef<(HTMLButtonElement | null)[]>([])
  useImperativeHandle(
    ref,
    () => ({
      update(camera, bodies) {
        const root = overlay.current!
        const w = root.clientWidth,
          h = root.clientHeight
        const projected = paths.map(({ direction }) => {
          const p = projectDestination(direction, camera, bodies)
          return p && { x: p.x * w, y: p.y * h }
        })
        // Resolve occultation before separating the markers. From Kepler-47
        // the directions of Sol and TRAPPIST-1 are just 0.65° apart.
        const visible = layoutSkyMarkers(projected, w, projected[0] && projected[1] ? skyFloor(root, h) : h)
        visible.forEach((p, i) => {
          const button = triggers.current[i]!
          if (button.hidden !== !p) button.hidden = !p
          if (!p) return
          const { x, y, source } = p
          const last = points.current[i]
          if (last?.x === x && last.y === y && last.source?.x === source?.x && last.source?.y === source?.y) return
          button.style.transform = `translate(${x - 14}px,${y - 14}px)`
          button.classList.toggle('split', !!source)
          if (source) {
            const dx = String(14 + source.x - x)
            const dy = String(14 + source.y - y)
            const line = button.querySelector('line')!
            const dot = button.querySelector('circle')!
            line.setAttribute('x2', dx)
            line.setAttribute('y2', dy)
            dot.setAttribute('cx', dx)
            dot.setAttribute('cy', dy)
            return
          }
          button.classList.toggle('left', (x < w / 2 && x > 150) || x > w - 150)
          button.classList.toggle('above', (y > 75 && y < h / 2) || y > h - 75)
        })
        points.current = visible
        if (active === null) return
        const p = visible[active]
        if (!p) {
          setActive(null)
          return
        }
        if (anchor.current?.x === p.x && anchor.current?.y === p.y) return
        anchor.current = p
        const card = root.querySelector<HTMLElement>('.chartCallout')
        if (card) placeCallout(card, p)
      },
    }),
    [active, paths],
  )
  useEffect(() => {
    if (modalOpen) return
    const outside = (e: PointerEvent) => {
      if (overlay.current?.contains(e.target as Node)) return
      for (const button of triggers.current) button?.blur()
      if (active !== null) setActive(null)
    }
    const key = (e: KeyboardEvent) => {
      if (e.key === 'Escape' && active !== null) {
        e.stopPropagation()
        setActive(null)
        triggers.current[active]?.focus()
      }
    }
    document.addEventListener('pointerdown', outside)
    if (active !== null) document.addEventListener('keydown', key)
    return () => {
      document.removeEventListener('pointerdown', outside)
      document.removeEventListener('keydown', key)
    }
  }, [active, modalOpen])
  return (
    <div
      className="skyDestination"
      ref={overlay}
      onKeyDown={(event) => {
        if (event.key === ' ') event.stopPropagation()
      }}
    >
      {paths.map(({ target }, i) => (
        <button
          key={target.scene}
          type="button"
          className="skyMarker"
          hidden
          ref={(el) => {
            triggers.current[i] = el
          }}
          aria-expanded={active === i}
          aria-label={`Explore ${target.name} in the sky`}
          onClick={(event) => {
            if (event.detail) event.currentTarget.blur()
            onOpen()
            anchor.current = points.current[i]
            setActive(active === i ? null : i)
          }}
        >
          <svg aria-hidden="true" width="28" height="28">
            <line x1="14" y1="14" />
            <circle r="1.7" />
          </svg>
          <span className="labelBox">{target.name}</span>
        </button>
      ))}
      {active !== null && (
        <Callout
          home={home}
          target={paths[active].target}
          onSystemSurvey={onSystemSurvey}
          anchor={anchor}
          onClose={(event) => {
            setActive(null)
            if (!event.detail) triggers.current[active]?.focus()
          }}
        />
      )}
    </div>
  )
}
