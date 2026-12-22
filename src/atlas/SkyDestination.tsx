import { useEffect, useImperativeHandle, useMemo, useRef, useState, type Ref } from 'react'
import type { Object3D, PerspectiveCamera } from 'three'
import { Callout, placeCallout } from './Callout'
import { projectDestination, route, systems, type Point, type System } from './systems'
import './destination.css'

export type SkyHandle = {
  update: (camera: PerspectiveCamera, bodies: readonly Object3D[]) => void
}

/** Project both destinations in the label pass. Keep only one active travel card. */
export function SkyDestination({ ref, home, onOpen }: { ref: Ref<SkyHandle>; home: System; onOpen: () => void }) {
  const paths = useMemo(
    () => systems.filter((s) => s !== home).map((s) => ({ target: s, direction: route(home, s).direction })),
    [home],
  )
  const [first, second] = paths
  const markers = [
    { target: first.target, name: first.target.name },
    { target: second.target, name: second.target.name },
    { target: first.target, companion: second.target, name: first.target.name + ' + ' + second.target.name },
  ]
  const [active, setActive] = useState<number | null>(null)
  const overlay = useRef<HTMLDivElement>(null)
  const anchor = useRef<Point | null>(null)
  const points = useRef<(Point | null)[]>([])
  const triggers = useRef<(HTMLButtonElement | null)[]>([])
  useImperativeHandle(
    ref,
    () => ({
      update(camera, bodies) {
        const root = overlay.current!
        const w = root.clientWidth,
          h = root.clientHeight
        const visible: (Point | null)[] = paths.map(({ direction }) => {
          const p = projectDestination(direction, camera, bodies)
          return p && { x: p.x * w, y: p.y * h }
        })
        // From Kepler-47 the two nearby systems are only 0.65° apart.
        // Check occultation first so a hidden destination can't join the group.
        const [a, b] = visible
        if (a && b && Math.hypot(a.x - b.x, a.y - b.y) < 40) {
          visible[0] = visible[1] = null
          visible.push({ x: (a.x + b.x) / 2, y: (a.y + b.y) / 2 })
        } else visible.push(null)
        visible.forEach((p, i) => {
          const button = triggers.current[i]!
          if (button.hidden !== !p) button.hidden = !p
          if (!p) return
          const { x, y } = p
          const last = points.current[i]
          if (last && last.x === x && last.y === y) return
          button.style.transform = `translate(${x - 14}px,${y - 14}px)`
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
  }, [active])
  return (
    <div className="skyDestination" ref={overlay}>
      {markers.map(({ name }, i) => (
        <button
          key={name}
          type="button"
          className="skyMarker"
          hidden
          ref={(el) => {
            triggers.current[i] = el
          }}
          aria-expanded={active === i}
          aria-label={`Explore ${name} in the sky`}
          onClick={(event) => {
            if (event.detail) event.currentTarget.blur()
            onOpen()
            anchor.current = points.current[i]
            setActive(active === i ? null : i)
          }}
        >
          <span className="labelBox">{name}</span>
        </button>
      ))}
      {active !== null && (
        <Callout
          home={home}
          target={markers[active].target}
          companion={markers[active].companion}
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
