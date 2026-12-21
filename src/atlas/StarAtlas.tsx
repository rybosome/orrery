import { useEffect, useLayoutEffect, useRef, useState } from 'react'
import { Callout } from './Callout'
import { mountChart } from './controller'
import type { Guide } from './draw'
import { route, systems, type System, type Target, type Point } from './systems'
import { step } from './view'
import './atlas.css'

const guides: Guide[] = ['rings', 'grid', 'off']
const labels = { rings: 'Rings', grid: 'Grid', off: 'Off' }

function GuideIcon({ guide }: { guide: Guide }) {
  return (
    <svg width="17" height="17" aria-hidden="true" viewBox="0 0 20 20" fill="none" stroke="currentColor">
      {guide === 'rings' ? (
        <>
          <circle cx="10" cy="10" r="8" />
          <circle cx="10" cy="10" r="4" />
          <circle cx="10" cy="10" r=".8" />
        </>
      ) : guide === 'grid' ? (
        <path d="M2 2h16v16H2zM7 2v16m6-16v16M2 7h16M2 13h16" />
      ) : (
        <path d="M2 2h16v16H2zM2 18 18 2" />
      )}
    </svg>
  )
}

/** The same chart and guide setting fill the tab and the expanded view. */
export default function StarAtlas({
  home,
  guide,
  setGuide,
  helpOpen,
  onHelp,
  onClose,
}: {
  home: System
  guide: Guide
  setGuide: (guide: Guide) => void
  helpOpen: boolean
  onHelp: () => void
  onClose: () => void
}) {
  const [expanded, expand] = useState(false)
  const [showGuide, setShowGuide] = useState(false)
  const [zoom, setZoom] = useState<'hover' | 'open' | null>(null)
  const zoomButton = useRef<HTMLButtonElement>(null)
  const [selection, setSelection] = useState<Target | null>(null)
  const [message, report] = useState('')
  const canvas = useRef<HTMLCanvasElement>(null)
  const chart = useRef<ReturnType<typeof mountChart> | null>(null)
  const anchor = useRef<Point | null>(null)
  useLayoutEffect(() => {
    const el = canvas.current!
    const controller = mountChart({ canvas: el, anchor, home, onSelect: setSelection, report })
    chart.current = controller
    return () => {
      controller.dispose()
      chart.current = null
    }
  }, [home])
  useLayoutEffect(() => {
    chart.current?.setGuide(guide)
  }, [guide])
  useEffect(() => {
    if (!showGuide) return
    const id = setTimeout(() => setShowGuide(false), 1250)
    return () => clearTimeout(id)
  }, [guide, showGuide])
  useEffect(() => {
    if (!zoom) return
    const dismiss = (event: Event) => {
      if (!zoomButton.current?.parentElement?.contains(event.target as Node)) setZoom(null)
    }
    document.addEventListener('pointerdown', dismiss, true)
    document.addEventListener('focusin', dismiss)
    return () => {
      document.removeEventListener('pointerdown', dismiss, true)
      document.removeEventListener('focusin', dismiss)
    }
  }, [zoom])
  useEffect(() => {
    if (!message) return
    const id = setTimeout(() => report(''), 3600)
    return () => clearTimeout(id)
  }, [message])
  function deselect() {
    chart.current?.select(null)
    canvas.current?.focus({ preventScroll: true })
  }
  useEffect(() => {
    if (helpOpen) return
    const key = (e: KeyboardEvent) => {
      if (e.altKey || e.metaKey || e.ctrlKey || e.defaultPrevented) return
      if (e.target instanceof HTMLSelectElement && e.key.startsWith('Arrow')) return
      const api = chart.current!
      switch (e.key.toLowerCase()) {
        case 'escape':
          if (zoom) {
            if (zoomButton.current?.parentElement?.contains(document.activeElement)) zoomButton.current.focus()
            setZoom(null)
          } else if (selection) deselect()
          else if (expanded) expand(false)
          else onClose()
          break
        case 'arrowup':
          api.drag(0, 48)
          break
        case 'arrowdown':
          api.drag(0, -48)
          break
        case 'arrowleft':
          api.drag(48, 0)
          break
        case 'arrowright':
          api.drag(-48, 0)
          break
        case '+':
        case '=':
          api.magnify(-step)
          break
        case '-':
          api.magnify(step)
          break
        case '0':
          api.fit()
          break
        case 'g':
          setGuide(guides[(guides.indexOf(guide) + 1) % guides.length])
          setShowGuide(true)
          break
        case 'f':
          expand((v) => !v)
          break
        case '?':
          onHelp()
          break
        default:
          return
      }
      e.preventDefault()
    }
    document.addEventListener('keydown', key)
    return () => document.removeEventListener('keydown', key)
  }, [helpOpen, onHelp, onClose, selection, expanded, guide, setGuide, zoom])
  const map = (
    <div className={`atlasMap ${expanded ? 'atlasExpanded' : ''}`}>
      <div className="atlasTools">
        <label className="btn atlasGuide">
          <span className={showGuide ? 'visible' : ''} aria-hidden="true">
            {labels[guide]}
          </span>
          <GuideIcon guide={guide} />
          <select
            aria-label="Chart guides"
            title={`Chart guides (G) · ${labels[guide]}`}
            value={guide}
            onChange={(e) => {
              setGuide(e.currentTarget.value as Guide)
              setShowGuide(true)
            }}
          >
            {guides.map((g) => (
              <option key={g} value={g}>
                {labels[g]}
              </option>
            ))}
          </select>
        </label>
        {expanded && (
          <button className="helpButton" type="button" aria-label="Orrery help" title="Help (?)" onClick={onHelp}>
            ?
          </button>
        )}
        <button
          type="button"
          className="btn"
          title={expanded ? 'Restore atlas (F)' : 'Expand atlas (F)'}
          aria-label={expanded ? 'Restore atlas' : 'Expand atlas'}
          onClick={() => expand(!expanded)}
        >
          <svg
            width="17"
            height="17"
            viewBox="0 0 20 20"
            aria-hidden="true"
            fill="none"
            stroke="currentColor"
            strokeWidth="1.5"
          >
            <path d={expanded ? 'M7 2v5H2m11-5v5h5M7 18v-5H2m11 5v-5h5' : 'M2 7V2h5m6 0h5v5M2 13v5h5m6 0h5v-5'} />
          </svg>
        </button>
      </div>
      <canvas
        ref={canvas}
        tabIndex={0}
        aria-label="Star map. Drag or use arrows to pan. Scroll, pinch or use plus and minus to zoom."
      />

      <div
        className="atlasZoom"
        onPointerEnter={(e) => {
          if (e.pointerType === 'mouse' && !e.buttons && !zoom) setZoom('hover')
        }}
        onPointerLeave={() => {
          if (zoom === 'hover') setZoom(null)
        }}
      >
        <button
          ref={zoomButton}
          type="button"
          className="btn"
          aria-label="Zoom controls"
          aria-expanded={!!zoom}
          title="Zoom and recenter"
          onClick={() => setZoom(zoom === 'open' ? null : 'open')}
        >
          <svg
            aria-hidden="true"
            width="19"
            height="19"
            viewBox="0 0 20 20"
            stroke="currentColor"
            strokeWidth="1.5"
            fill="none"
          >
            <circle cx="8.5" cy="8.5" r="6.75" />
            <path d="M13.5 13.5l5 5M5.5 7h6m-3-3v6m-3 2h6" />
          </svg>
        </button>
        {zoom && (
          <div className="atlasZoomActions">
            <button
              type="button"
              className="btn"
              aria-label="Zoom in"
              title="Zoom in (+)"
              onClick={() => chart.current?.magnify(-step)}
            >
              +
            </button>
            <button
              type="button"
              className="btn"
              aria-label="Zoom out"
              title="Zoom out (-)"
              onClick={() => chart.current?.magnify(step)}
            >
              −
            </button>
            <button
              type="button"
              className="btn"
              aria-label="Center on current system"
              title="Center on current system (0)"
              onClick={() => chart.current?.fit()}
            >
              <svg aria-hidden="true" width="18" height="18" viewBox="0 0 20 20" stroke="currentColor" fill="none">
                <circle cx="10" cy="10" r="6" />
                <circle cx="10" cy="10" r="2" />
                <path d="M10 1v5m0 8v5M1 10h5m8 0h5" />
              </svg>
            </button>
          </div>
        )}
      </div>
      {selection && (
        <Callout
          target={selection}
          home={home}
          anchor={anchor}
          onClose={deselect}
          onCenter={() => chart.current?.center(selection)}
        />
      )}
      {message && (
        <div className="atlasNotice panel" role="status">
          {message}
        </div>
      )}
    </div>
  )
  return (
    <>
      {map}
      <div className="atlasRoutes" role="group" aria-label="Systems">
        {systems.map((s) => {
          const trip = route(home, s)
          return (
            <button
              key={s.scene}
              type="button"
              className="btn"
              aria-label={'Inspect ' + s.title}
              aria-description={
                s === home
                  ? 'Current system'
                  : `${trip.projected.toFixed(1)} light-years on the map, ${trip.label} light-years in 3D`
              }
              aria-pressed={selection === s}
              aria-current={s === home ? 'location' : undefined}
              onClick={() => {
                chart.current?.center(s)
                chart.current?.select(s)
              }}
            >
              {s.name}
              <span>{s === home ? 'HERE' : trip.label + ' ly'}</span>
            </button>
          )
        })}
      </div>
    </>
  )
}
