import { useEffect, useLayoutEffect, useRef, useState } from 'react'
import { InfoOverlay } from '../ui/InfoOverlay'
import { Callout } from './Callout'
import { mountChart } from './controller'
import type { Guide } from './draw'
import { systems, type System, type Target, type Point } from './systems'
import { step } from './view'
import './atlas.css'

const guides: Guide[] = ['rings', 'grid', 'off']
const labels = { rings: 'Range rings', grid: 'Grid lines', off: 'Hide guides' }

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

/** A single continuous chart, with independent compact and expanded guide preferences. */
export default function StarAtlas({ home, onClose }: { home: System; onClose: () => void }) {
  const [expanded, expand] = useState(false)
  const [preferences, setPreferences] = useState<{ pane: Guide; full: Guide }>({ pane: 'rings', full: 'grid' })
  const size = expanded ? 'full' : 'pane',
    guide = preferences[size]
  const [selection, setSelection] = useState<Target | null>(null)
  const [help, setHelp] = useState(false)
  const [message, report] = useState('')
  const canvas = useRef<HTMLCanvasElement>(null)
  const chart = useRef<ReturnType<typeof mountChart> | null>(null)
  const anchor = useRef<Point | null>(null)
  useLayoutEffect(() => {
    const el = canvas.current!
    const controller = mountChart({ canvas: el, anchor, home, onSelect: setSelection, report })
    chart.current = controller
    el.focus({ preventScroll: true })
    return () => {
      controller.dispose()
      chart.current = null
    }
  }, [home])
  useLayoutEffect(() => {
    chart.current?.setGuide(guide)
  }, [guide])
  useEffect(() => {
    if (!message) return
    const id = setTimeout(() => report(''), 3600)
    return () => clearTimeout(id)
  }, [message])
  function chooseGuide(next: Guide) {
    setPreferences((prev) => ({ ...prev, [size]: next }))
  }
  function deselect() {
    chart.current?.select(null)
    canvas.current?.focus({ preventScroll: true })
  }
  useEffect(() => {
    if (help) return
    const key = (e: KeyboardEvent) => {
      if (e.altKey || e.metaKey || e.ctrlKey || e.defaultPrevented) return
      const api = chart.current!
      switch (e.key.toLowerCase()) {
        case 'escape':
          if (selection) deselect()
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
          setPreferences((prev) => ({ ...prev, [size]: guides[(guides.indexOf(guide) + 1) % guides.length] }))
          break
        case 'f':
          expand((v) => !v)
          break
        case '?':
          setHelp(true)
          break
        default:
          return
      }
      e.preventDefault()
    }
    document.addEventListener('keydown', key)
    return () => document.removeEventListener('keydown', key)
  }, [help, onClose, selection, expanded, guide, size])
  return (
    <>
      <section id="star-atlas" aria-label="Star atlas" className={`panel starAtlas ${expanded ? 'atlasExpanded' : ''}`}>
        <div className="atlasHeader">
          <h2>Star atlas</h2>
          <div className="atlasGuides" role="group" aria-label="Chart guides">
            {guides.map((g) => (
              <button
                key={g}
                type="button"
                className="btn"
                aria-label={labels[g]}
                title={labels[g]}
                aria-pressed={guide === g}
                onClick={() => chooseGuide(g)}
              >
                <GuideIcon guide={g} />
              </button>
            ))}
          </div>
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
          <button
            type="button"
            className="btn atlasHelp"
            aria-label="Atlas help"
            title="Atlas help (?)"
            onClick={() => setHelp(true)}
          >
            ?
          </button>
          <button
            type="button"
            className="btn atlasClose"
            aria-label="Close atlas"
            title="Close atlas"
            onClick={onClose}
          >
            ×
          </button>
        </div>
        <div className="atlasMap">
          <canvas
            ref={canvas}
            tabIndex={0}
            aria-label="Star map. Drag or use arrows to pan. Scroll, pinch or use plus and minus to zoom."
          />
          {systems.map((s) => (
            <button
              key={s.scene}
              type="button"
              className="btn atlasKeyboard"
              onClick={() => {
                chart.current?.center(s)
                chart.current?.select(s)
              }}
            >
              Inspect {s.title}
            </button>
          ))}
          <div className="atlasZoom">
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
              aria-label="Fit both systems"
              title="Fit both systems (0)"
              onClick={() => chart.current?.fit()}
            >
              <svg aria-hidden="true" width="18" height="18" viewBox="0 0 20 20" stroke="currentColor" fill="none">
                <circle cx="10" cy="10" r="6" />
                <circle cx="10" cy="10" r="2" />
                <path d="M10 1v5m0 8v5M1 10h5m8 0h5" />
              </svg>
            </button>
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
      </section>
      <InfoOverlay isOpen={help} title="Star atlas" onClose={() => setHelp(false)}>
        <p>
          Drag or use the arrow keys to pan. Scroll vertically or pinch to zoom. The target button fits both systems.
          Select the shared marker in the Milky Way to return.
        </p>
        <p>
          Orange marks the other system. Select its star to travel. Other stars and clusters give context. Rings follow
          your selection. The grid starts at your home system.
        </p>
        <p>F expands the chart, G changes guides and 0 fits both systems. Escape steps back.</p>
        <p>
          Looking down from Galactic north, the disk projection shows a 22.3 light-year gap. The true separation is 40.5
          light-years. The sample is incomplete. Brightness, haze and spiral structure are illustrative.
        </p>
        <p>
          Projected stars from{' '}
          <a href="https://github.com/astronexus/HYG-Database/blob/main/hyg/README.md">David Nash, HYG 4.1</a> (
          <a href="https://creativecommons.org/licenses/by-sa/4.0/">CC BY-SA 4.0</a>). Clusters from{' '}
          <a href="https://doi.org/10.26093/cds/vizier/bc-n1/lbbe">Hunt &amp; Reffert (2023)</a> via VizieR.
        </p>
        <p>
          <a href="https://www.esa.int/media/the-best-milky-way-map-by-gaia">Milky Way illustration</a> © ESA/Gaia/DPAC,
          Stefan Payne-Wardenaar. Green adaptation under{' '}
          <a href="https://creativecommons.org/licenses/by-sa/3.0/igo/">CC BY-SA 3.0 IGO</a>.
        </p>
      </InfoOverlay>
    </>
  )
}
