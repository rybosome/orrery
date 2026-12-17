import { useEffect, useImperativeHandle, useRef, useState, type Ref } from 'react'
import type { Object3D, PerspectiveCamera } from 'three'
import { Callout, placeCallout } from './Callout'
import { projectDestination, type Point, type System } from './systems'
import './destination.css'

export type SkyHandle = {
  update: (camera: PerspectiveCamera, bodies: readonly Object3D[]) => void
}

/** Track the other system in the same render pass as the planet labels. */
export function SkyDestination({
  ref,
  home,
  destination,
  onOpen,
}: {
  ref: Ref<SkyHandle>
  home: System
  destination: System
  onOpen: () => void
}) {
  const [show, setShow] = useState(false)
  const overlay = useRef<HTMLDivElement>(null)
  const anchor = useRef<Point | null>(null)
  const trigger = useRef<HTMLButtonElement>(null)
  useImperativeHandle(
    ref,
    () => ({
      update(camera, bodies) {
        const root = overlay.current!,
          button = trigger.current!
        const p = projectDestination(destination, camera, bodies)
        if (button.hidden !== !p) button.hidden = !p
        if (!p) {
          anchor.current = null
          if (show) setShow(false)
          return
        }
        const w = root.clientWidth,
          h = root.clientHeight
        const x = p.x * w,
          y = p.y * h
        if (anchor.current?.x === x && anchor.current?.y === y) return
        anchor.current = { x, y }
        button.style.transform = `translate(${x - 14}px,${y - 14}px)`
        button.classList.toggle('left', (p.x < 0.5 && x > 150) || x > w - 150)
        button.classList.toggle('above', (y > 75 && p.y < 0.5) || y > h - 75)
        const card = root.querySelector<HTMLElement>('.chartCallout')
        if (card) placeCallout(card, anchor.current)
      },
    }),
    [show, destination],
  )
  useEffect(() => {
    const outside = (e: PointerEvent) => {
      if (overlay.current?.contains(e.target as Node)) return
      // Camera gestures cancel the canvas's default pointer handling, so they
      // won't move focus off the diamond after keyboard dismissal.
      trigger.current?.blur()
      if (show) setShow(false)
    }
    const key = (e: KeyboardEvent) => {
      if (e.key === 'Escape') {
        e.stopPropagation()
        setShow(false)
        trigger.current?.focus()
      }
    }
    document.addEventListener('pointerdown', outside)
    if (show) document.addEventListener('keydown', key)
    return () => {
      document.removeEventListener('pointerdown', outside)
      document.removeEventListener('keydown', key)
    }
  }, [show])
  return (
    <div className="skyDestination" ref={overlay}>
      <button
        type="button"
        className="skyMarker"
        hidden
        ref={trigger}
        aria-expanded={show}
        aria-label={`Explore ${destination.name} in the sky`}
        onClick={(event) => {
          // Keep keyboard return focus, but don't leave a pointer-activated sky marker focused.
          if (event.detail) event.currentTarget.blur()
          onOpen()
          setShow(!show)
        }}
      >
        <span className="labelBox">{destination.name}</span>
      </button>
      {show && (
        <Callout
          target={destination}
          home={home}
          anchor={anchor}
          onClose={(event) => {
            setShow(false)
            if (!event.detail) trigger.current?.focus()
          }}
        />
      )}
    </div>
  )
}
