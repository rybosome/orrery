import { useCallback, useEffect, useRef } from 'react'
import type { SceneDefinition, SceneTimeDefinition } from '../scenes/sceneDefinition.js'
import { Sources } from './ResearchPanel.js'

/** Props for {@link HelpOverlay}. */
export interface HelpOverlayProps {
  isOpen: boolean
  definition: SceneDefinition
  onClose: () => void
}

/** Summarize the primary star and companion body counts in a scene. */
export function summarizeSceneBodies(definition: SceneDefinition): string {
  const star =
    definition.bodies.find((b) => b.id === definition.primaryLight.bodyId) ??
    definition.bodies.find((b) => b.kind === 'star')
  const starLabel = star?.style.label ?? 'the star'

  let planets = 0
  let moons = 0
  for (const body of definition.bodies) {
    if (body.kind === 'planet') planets += 1
    else if (body.kind === 'moon') moons += 1
  }

  const stars = definition.bodies.filter((b) => b.kind === 'star').length
  const parts = [stars > 1 ? `${stars} stars` : starLabel]
  if (planets > 0) parts.push(`${planets} ${planets === 1 ? 'planet' : 'planets'}`)
  if (moons > 0) parts.push(`${moons} ${moons === 1 ? 'moon' : 'moons'}`)

  if (parts.length === 1) return parts[0]!
  if (parts.length === 2) return `${parts[0]} and ${parts[1]}`
  return `${parts.slice(0, -1).join(', ')}, and ${parts[parts.length - 1]}`
}

/** Format a scene's UTC coverage window as a concise date range. */
export function formatSceneTimeRange(time: Pick<SceneTimeDefinition, 'minUtc' | 'maxUtc'>): string {
  const startDate = time.minUtc.length >= 10 ? time.minUtc.slice(0, 10) : time.minUtc
  const endDate = time.maxUtc.length >= 10 ? time.maxUtc.slice(0, 10) : time.maxUtc
  return `${startDate} to ${endDate} UTC`
}

function SolCredits({ definition }: { definition: SceneDefinition }) {
  return (
    <details>
      <summary>Sources &amp; credits</summary>
      <p>
        The clock sets the planets’ positions and lighting. The clouds reflect observations from specific dates.
        Changing the clock won’t recreate the weather on that day.
      </p>
      {definition.bodies.map(({ id, research }) =>
        research ? (
          <details key={id} name="sol-imagery" className="helpControlGroup">
            <summary>{research.artworkLabel}</summary>
            <p>{research.observations}</p>
            <p>{research.assumptions}</p>
            <p>{research.interpretation}</p>
            <Sources links={[...research.observationSources, ...research.modelSources]} />
          </details>
        ) : null,
      )}
      <a href="https://github.com/rybosome/orrery/blob/main/CREDITS.md" target="_blank" rel="noopener noreferrer">
        All image credits ↗
      </a>
    </details>
  )
}

/** Modal help dialog describing the viewer and its controls. */
export function HelpOverlay({ isOpen, definition, onClose }: HelpOverlayProps) {
  const dialogRef = useRef<HTMLDivElement | null>(null)

  // Close on Escape key without triggering underlying canvas shortcuts
  useEffect(() => {
    if (!isOpen) return

    const handleKeyDown = (e: KeyboardEvent) => {
      if (e.key === 'Escape') {
        e.preventDefault()
        e.stopPropagation()
        onClose()
      }
    }

    document.addEventListener('keydown', handleKeyDown)
    return () => document.removeEventListener('keydown', handleKeyDown)
  }, [isOpen, onClose])

  // Auto-focus close button on open and restore previous focus on close
  useEffect(() => {
    if (!isOpen || !dialogRef.current) return

    const previousFocus = document.activeElement instanceof HTMLElement ? document.activeElement : null
    const closeButton = dialogRef.current.querySelector<HTMLButtonElement>('.helpCloseButton')
    closeButton?.focus()

    return () => {
      if (previousFocus?.isConnected) previousFocus.focus()
    }
  }, [isOpen])

  const handleBackdropClick = useCallback(
    (e: React.MouseEvent) => {
      if (e.target === e.currentTarget) {
        onClose()
      }
    },
    [onClose],
  )

  if (!isOpen) return null

  const starLabel = definition.bodies.find((b) => b.id === definition.primaryLight.bodyId)?.style.label ?? 'the star'
  const bodySummary = summarizeSceneBodies(definition)
  const timeRange = formatSceneTimeRange(definition.time)

  return (
    <div className="helpBackdrop" onClick={handleBackdropClick} role="presentation">
      <div ref={dialogRef} className="helpDialog" role="dialog" aria-modal="true" aria-labelledby="help-title">
        <div className="helpHeader">
          <h2 id="help-title" className="helpTitle">
            Orrery Help
          </h2>
          <button className="helpCloseButton" onClick={onClose} type="button" aria-label="Close help">
            ×
          </button>
        </div>

        <div className="helpContent">
          <section className="helpSection">
            <h3 className="helpSectionTitle">About</h3>
            <p>
              Orrery is an interactive 3D viewer for exploring planetary systems using real ephemeris data. Positions
              and orientations are computed in the browser with{' '}
              <a href="https://github.com/rybosome/tspice" target="_blank" rel="noopener noreferrer">
                tspice
              </a>
              , a TypeScript wrapper for NASA's SPICE toolkit.
            </p>
            <p>
              You’re viewing <strong>{definition.id === 'sol' ? 'Sol (our system)' : definition.title}</strong>. The
              scene includes {definition.id === 'sol' ? 'the ' : ''}
              {bodySummary}.
            </p>
            {definition.id === 'sol' && <SolCredits definition={definition} />}
          </section>

          <section className="helpSection">
            <h3 className="helpSectionTitle">Star atlas &amp; travel</h3>
            <p>
              Select a system in <strong>Controls → Atlas</strong> or tap its orange diamond in the sky. Both open the
              same card. Choose <strong>Travel</strong> to visit another system. For TRAPPIST-1 and Kepler-47, choose{' '}
              <strong>System survey</strong> to explore without traveling.
            </p>
            {definition.id === 'kepler-47' && (
              <p>
                From Kepler-47, Sol and TRAPPIST-1 appear close together. Their diamonds stay separate so you can tap
                either one. Thin lines point to their true positions.
              </p>
            )}
            <p>
              The survey opens on <strong>Overview</strong>, with sections on <strong>Observations</strong>,{' '}
              <strong>Reconstruction</strong> and <strong>Interpretation</strong>. Choose a time window to compare
              modeled and measured transits.
            </p>
            <p>
              Explore transit times in <strong>Observed</strong>, orbits in <strong>Modeled</strong> and artwork in{' '}
              <strong>Imagined</strong>. The <strong>Field guide</strong> brings these together for each world.
            </p>
            <p>
              On the map, drag or use the arrow keys to pan. Scroll, pinch or press + and − to zoom. Hover over or tap
              the magnifier to zoom or recenter. Select a shared map marker to zoom in.
            </p>
            <p>
              The rings and grid measure from your current system. <strong>Map</strong> matches those guides.{' '}
              <strong>3D</strong> includes the difference in height above or below the Galactic plane.
            </p>
            <p>
              Use the guide icon or press <strong>G</strong> to change guides. <strong>F</strong> switches size and{' '}
              <strong>0</strong> recenters the map. Escape steps back.
            </p>
            <details>
              <summary>Map distances, sources and credits</summary>
              <p>
                Looking down from Galactic north, we see Sol and TRAPPIST-1 projected onto the Galactic plane. Their
                projected distance is 22.3 light-years. They are 40.5 light-years apart in space. The sample is
                incomplete. Brightness, haze and spiral structure are illustrative.
              </p>
              <p>
                Projected stars from{' '}
                <a href="https://github.com/astronexus/HYG-Database/blob/main/hyg/README.md">David Nash, HYG 4.1</a> (
                <a href="https://creativecommons.org/licenses/by-sa/4.0/">CC BY-SA 4.0</a>). Clusters from{' '}
                <a href="https://doi.org/10.26093/cds/vizier/bc-n1/lbbe">Hunt &amp; Reffert (2023)</a> via VizieR.
              </p>
              <p>
                <a href="https://www.esa.int/media/the-best-milky-way-map-by-gaia">Milky Way illustration</a> ©
                ESA/Gaia/DPAC, Stefan Payne-Wardenaar. Green adaptation under{' '}
                <a href="https://creativecommons.org/licenses/by-sa/3.0/igo/">CC BY-SA 3.0 IGO</a>.
              </p>
            </details>
          </section>

          <section className="helpSection">
            <h3 className="helpSectionTitle">Camera &amp; selection</h3>
            <div className="helpControls">
              <div className="helpControlGroup">
                <h4 className="helpControlGroupTitle">Desktop mouse &amp; trackpad</h4>
                <ul className="helpControlList">
                  <li>
                    <strong>Left-drag:</strong> Orbit around the target
                  </li>
                  <li>
                    <strong>Right-drag:</strong> Free-look (turn camera in place)
                  </li>
                  <li>
                    <strong>Shift + Left-drag / Middle-drag:</strong> Pan
                  </li>
                  <li>
                    <strong>Shift + Right-drag:</strong> Roll (tilt camera)
                  </li>
                  <li>
                    <strong>Scroll / trackpad:</strong> Zoom in or out
                  </li>
                </ul>
              </div>
              <div className="helpControlGroup">
                <h4 className="helpControlGroupTitle">Touch devices</h4>
                <ul className="helpControlList">
                  <li>
                    <strong>1-finger drag:</strong> Orbit (default), Pan, or Free-look
                  </li>
                  <li>
                    <strong>2-finger drag:</strong> Pan
                  </li>
                  <li>
                    <strong>Pinch:</strong> Zoom in or out
                  </li>
                  <li>
                    <strong>2-finger twist:</strong> Roll (tilt camera)
                  </li>
                </ul>
                <p>
                  On touch and narrow screens, use the <strong>Look</strong> and <strong>Pan</strong> toggles in the{' '}
                  <strong>CONTROLS</strong> header to switch what 1-finger drag does. If both are active, Look takes
                  priority over Pan.
                </p>
              </div>
              <div className="helpControlGroup">
                <h4 className="helpControlGroupTitle">Selecting &amp; inspecting bodies</h4>
                <p>
                  Click or tap any body to select it, center the view, and open the Selection Inspector (use{' '}
                  <strong>+</strong> / <strong>−</strong> for physical properties and state vectors). Click or tap empty
                  space to deselect.
                </p>
                <p>
                  Under <strong>Controls → Guides</strong>, choose any body from <strong>Focus</strong> and select{' '}
                  <strong>Inspect</strong> beside it to open or close its inspector.
                </p>
                {(definition.id === 'trappist-1' || definition.id === 'kepler-47') && (
                  <p>
                    For {definition.id === 'trappist-1' ? 'the star or any planet' : 'any planet'}, choose{' '}
                    <strong>+ → Field guide</strong> in the inspector to open its entry directly.
                  </p>
                )}
              </div>
            </div>
          </section>

          <section className="helpSection">
            <h3 className="helpSectionTitle">Keyboard shortcuts</h3>
            <div className="helpControls">
              <div className="helpControlGroup">
                <h4 className="helpControlGroupTitle">Camera</h4>
                <ul className="helpControlList">
                  <li>
                    <strong>Arrow keys:</strong> Orbit (yaw / pitch)
                  </li>
                  <li>
                    <strong>Shift + Arrow keys:</strong> Pan
                  </li>
                  <li>
                    <strong>W / A / S / D:</strong> Pan (alternate)
                  </li>
                  <li>
                    <strong>+ / = and −:</strong> Zoom in / out
                  </li>
                  <li>
                    <strong>Q / E:</strong> Roll left / right
                  </li>
                  <li>
                    <strong>F or C:</strong> Center on focused body (undo pan)
                  </li>
                  <li>
                    <strong>Esc:</strong> Reset free-look &amp; roll (or close open dialogs)
                  </li>
                  <li>
                    <strong>R or Home:</strong> Reset camera to the current body's default view
                  </li>
                </ul>
              </div>
              <div className="helpControlGroup">
                <h4 className="helpControlGroupTitle">Time</h4>
                <ul className="helpControlList">
                  <li>
                    <strong>Space:</strong> Play / pause
                  </li>
                  <li>
                    <strong>[ / ]:</strong> Step time backward / forward
                  </li>
                </ul>
              </div>
              <div className="helpControlGroup">
                <h4 className="helpControlGroupTitle">View &amp; UI</h4>
                <ul className="helpControlList">
                  <li>
                    <strong>L:</strong> Toggle body labels
                  </li>
                  <li>
                    <strong>?:</strong> Toggle this help dialog
                  </li>
                </ul>
              </div>
            </div>
          </section>

          <section className="helpSection">
            <h3 className="helpSectionTitle">Controls panel</h3>
            <p>
              Expand <strong>CONTROLS</strong> in the corner for full scene settings (many controls also have inline{' '}
              <strong>?</strong> tips):
            </p>
            <ul className="helpControlList">
              <li>
                <strong>ATLAS</strong> opens the neighborhood map and travel controls.
              </li>
              <li>
                <strong>TIME:</strong> UTC/ET clock, timeline scrubber, playback direction, speed ladder, and time
                quantum.
              </li>
              <li>
                <strong>SCALE</strong> includes the planetary and solar presets, body sizes, zoom distance and field of
                view.
              </li>
              <li>
                <strong>GUIDES</strong> lets you choose a target. <strong>Face the star</strong> frames {starLabel} and
                your target at true size. Turn on <strong>Scale bar at focus</strong> to measure distance at the target.
                You can also toggle labels, label occlusion, body-fixed axes and {definition.coordinates.frame} axes
                here.
              </li>
              <li>
                <strong>ORBITS:</strong> Orbit path lines and sampling quality.
              </li>
              <li>
                <strong>SYSTEM:</strong> Background sky and Render HUD toggles, plus{' '}
                <strong>Create snapshot URL</strong> to share the exact current view and settings.
              </li>
              <li>
                <strong>RENDERING:</strong> Star emission, lighting, and bloom tuning.
              </li>
            </ul>
          </section>

          <section className="helpSection">
            <h3 className="helpSectionTitle">Data &amp; limitations</h3>
            <p>
              <strong>{definition.title}</strong> runs on bundled SPICE kernels covering {timeRange} in the{' '}
              <code>{definition.coordinates.frame}</code> frame. Available bodies and dates are limited to these
              packaged kernels—uploading custom kernels isn't supported in the viewer.
            </p>
          </section>
        </div>
      </div>
    </div>
  )
}
