import { Fragment, useEffect, useId, useMemo, useState } from 'react'
import type { SpiceAsync } from '@rybosome/tspice'
import type { BodyRef, FrameId } from '../spice/types.js'
import type { SceneBodyDefinition } from '../scenes/sceneDefinition.js'
import { getNaifExtras, type NaifExtras } from '../data/naifExtras.js'
import { useTimeStoreSelector, type TimeStore } from '../time/timeStore.js'
import { ResearchPanel } from './ResearchPanel.js'

interface SelectionInspectorProps {
  timeStore: TimeStore
  selectedBody: string
  focusBody: string
  bodiesById: ReadonlyMap<string, SceneBodyDefinition>
  spice: SpiceAsync
  observer: BodyRef
  observerLabel: string
  frame: FrameId
}

/** Format a distance in km with appropriate units. */
function formatDistance(km: number): string {
  const absKm = Math.abs(km)
  if (absKm < 1) {
    return `${(km * 1000).toFixed(1)} m`
  }
  if (absKm < 1000) {
    return `${km.toFixed(1)} km`
  }
  if (absKm < 1_000_000) {
    return `${(km / 1000).toFixed(2)} × 10³ km`
  }
  if (absKm < 1_000_000_000) {
    return `${(km / 1_000_000).toFixed(2)} × 10⁶ km`
  }
  return `${(km / 1_000_000_000).toFixed(3)} × 10⁹ km`
}

/** Format a velocity in km/s with appropriate units. */
function formatVelocity(kmPerSec: number): string {
  const absV = Math.abs(kmPerSec)
  if (absV < 0.001) {
    return `${(kmPerSec * 1000).toFixed(2)} m/s`
  }
  if (absV < 1) {
    return `${(kmPerSec * 1000).toFixed(1)} m/s`
  }
  return `${kmPerSec.toFixed(2)} km/s`
}

/** Format a radius in km with appropriate units. */
function formatRadius(km: number): string {
  if (km < 1000) {
    return `${km.toFixed(1)} km`
  }
  return `${(km / 1000).toFixed(1)} × 10³ km`
}

/** Format orbital period in appropriate units. */
function formatOrbitalPeriod(seconds: number): string {
  const days = seconds / 86_400
  if (days < 1) {
    const hours = seconds / 3600
    return `${hours.toFixed(1)} hours`
  }
  if (days < 365) {
    return `${days.toFixed(1)} days`
  }
  const years = days / 365.256
  return `${years.toFixed(2)} years`
}

/** Compute magnitude of a 3D vector. */
function magnitude(v: readonly [number, number, number]): number {
  return Math.sqrt(v[0] * v[0] + v[1] * v[1] + v[2] * v[2])
}

const SUPERSCRIPT_MAP: Readonly<Record<string, string>> = {
  '0': '⁰',
  '1': '¹',
  '2': '²',
  '3': '³',
  '4': '⁴',
  '5': '⁵',
  '6': '⁶',
  '7': '⁷',
  '8': '⁸',
  '9': '⁹',
  '-': '⁻',
}

function toSuperscript(n: number): string {
  return String(n)
    .split('')
    .map((c) => SUPERSCRIPT_MAP[c] ?? c)
    .join('')
}

function formatScientific(n: number, digits = 3): string {
  const [mantissa, exponentRaw] = n.toExponential(digits).split('e')
  const exponent = Number(exponentRaw)
  return `${mantissa} × 10${toSuperscript(exponent)}`
}

type ExtrasRow = { label: string; value: string }
type ExtrasGroup = { title: string; rows: ExtrasRow[] }

function buildExtrasGroups(
  extras: NaifExtras,
  opts?: {
    orbitalPeriodSec?: number | null
    fallbackRadiusKm?: number | null
  },
): ExtrasGroup[] {
  const groups: ExtrasGroup[] = []

  const physicalRows: ExtrasRow[] = []
  if (extras.meanRadiusKm != null) {
    physicalRows.push({ label: 'Mean radius', value: formatRadius(extras.meanRadiusKm) })
  } else if (opts?.fallbackRadiusKm != null) {
    physicalRows.push({ label: 'Radius', value: formatRadius(opts.fallbackRadiusKm) })
  }
  if (extras.massKg != null) {
    physicalRows.push({ label: 'Mass', value: `${formatScientific(extras.massKg)} kg` })
  }
  if (extras.densityGcm3 != null) {
    physicalRows.push({ label: 'Density', value: `${extras.densityGcm3.toFixed(2)} g/cm³` })
  }
  if (physicalRows.length > 0) {
    groups.push({ title: 'Physical properties', rows: physicalRows })
  }

  const dynamicsRows: ExtrasRow[] = []
  if (extras.surfaceGravityMs2 != null) {
    dynamicsRows.push({ label: 'Gravity', value: `${extras.surfaceGravityMs2.toFixed(2)} m/s²` })
  }
  if (extras.escapeVelocityKms != null) {
    dynamicsRows.push({ label: 'Escape v', value: `${extras.escapeVelocityKms.toFixed(2)} km/s` })
  }
  if (opts?.orbitalPeriodSec != null) {
    dynamicsRows.push({ label: 'Orbital period', value: formatOrbitalPeriod(opts.orbitalPeriodSec) })
  }
  if (dynamicsRows.length > 0) {
    groups.push({ title: 'Dynamics', rows: dynamicsRows })
  }

  const reflectivityRows: ExtrasRow[] = []
  if (extras.meanTemperatureK != null) {
    reflectivityRows.push({ label: 'Mean temp', value: `${extras.meanTemperatureK.toFixed(0)} K` })
  }
  if (extras.bondAlbedo != null) {
    reflectivityRows.push({ label: 'Bond albedo', value: extras.bondAlbedo.toFixed(3) })
  }
  if (extras.geometricAlbedo != null) {
    reflectivityRows.push({ label: 'Geom. albedo', value: extras.geometricAlbedo.toFixed(3) })
  }
  if (extras.atmosphereSummary) {
    reflectivityRows.push({ label: 'Atmosphere', value: extras.atmosphereSummary })
  }
  if (reflectivityRows.length > 0) {
    groups.push({ title: 'Reflectivity / thermal', rows: reflectivityRows })
  }

  return groups
}

/** Format body kind for display. */
function formatBodyKind(kind: string): string {
  return kind.charAt(0).toUpperCase() + kind.slice(1)
}

/** UI panel showing details and live SPICE state for the currently selected body. */
export function SelectionInspector(props: SelectionInspectorProps) {
  const { selectedBody, bodiesById } = props
  const body = bodiesById.get(selectedBody)
  const bodyLabel = body?.style.label ?? selectedBody
  const research = body?.research
  const [showAdvanced, setShowAdvanced] = useState(false)
  const [showResearch, setShowResearch] = useState(false)
  const reading = research && showResearch
  const panelId = useId()
  const label = showAdvanced ? 'Show basic info' : 'Show advanced info'
  const dataToggle = (
    <button
      className={`selectionInspectorToggle ${showAdvanced ? 'selectionInspectorToggleActive' : ''}`}
      onClick={() => setShowAdvanced((v) => !v)}
      type="button"
      aria-expanded={showAdvanced}
      aria-label={label}
      title={label}
    >
      {showAdvanced ? '−' : '+'}
    </button>
  )

  return (
    <aside
      className={`selectionInspector${research ? ' selectionInspectorWithResearch' : ''}`}
      aria-label={bodyLabel}
      onKeyDown={(event) => {
        // Leave activation and scrolling keys to the inspector instead of the camera.
        if ([' ', 'ArrowDown', 'ArrowUp', 'Home', 'End'].includes(event.key)) event.stopPropagation()
      }}
    >
      <div className="selectionInspectorHeader">
        <div>
          <span className="selectionInspectorTitle">{bodyLabel}</span>
          {research && <div className="selectionArtworkLabel">{research.artworkLabel}</div>}
        </div>
        {research ? (
          <button
            type="button"
            className="btn researchToggle"
            aria-expanded={showResearch}
            aria-controls={panelId}
            onClick={() => setShowResearch((open) => !open)}
          >
            Research &amp; art <span aria-hidden="true">{showResearch ? '−' : '+'}</span>
          </button>
        ) : (
          dataToggle
        )}
      </div>
      {research && (
        <div id={panelId} hidden={!reading} className="selectionInspectorScroll" key={selectedBody} tabIndex={0}>
          {reading && <ResearchPanel research={research} />}
        </div>
      )}
      {!reading && (
        <>
          {research && (
            <div className="selectionModelHeader">
              Model data
              {dataToggle}
            </div>
          )}
          <ModelData key={selectedBody} {...props} showAdvanced={showAdvanced} />
        </>
      )}
    </aside>
  )
}

// Only subscribe to playback and query SPICE while the numbers are visible.
function ModelData({
  selectedBody,
  focusBody,
  bodiesById,
  spice,
  observer,
  observerLabel,
  frame,
  timeStore,
  showAdvanced,
}: SelectionInspectorProps & { showAdvanced: boolean }) {
  type BodyInfo = {
    positionKm: readonly [number, number, number]
    positionMagnitude: number
    velocityKmPerSec: readonly [number, number, number]
    velocityMagnitude: number
    distanceToFocusKm: number | null
    velocityRelToFocusKmPerSec: number | null
    velocityRelToFocusVector: readonly [number, number, number] | null
    orbitalPeriodSec: number | null
  }

  const [bodyInfo, setBodyInfo] = useState<BodyInfo | null>(null)

  // IMPORTANT:
  // This component is the only place that needs live ET updates for the inspector.
  // Keeping the subscription here prevents the entire <SceneCanvas> tree from
  // re-rendering every animation frame when playback is running (which can feel
  // like taps/gestures are being "eaten" on mobile).
  const etSec = useTimeStoreSelector(timeStore, (s) => s.etSec)

  const bodyDefinition = bodiesById.get(selectedBody)
  const focusDefinition = bodiesById.get(focusBody)
  const selectedBodyForSpice = bodyDefinition?.body
  const focusBodyForSpice = focusDefinition?.body
  const orbitalPeriodSec = bodyDefinition?.orbitGuide?.periodSec ?? null
  const unavailableReason = !bodyDefinition
    ? `Unsupported target: ${selectedBody}`
    : !focusDefinition
      ? `Unsupported focus: ${focusBody}`
      : null

  useEffect(() => {
    let cancelled = false

    if (selectedBodyForSpice == null || focusBodyForSpice == null) {
      setBodyInfo(null)
      return
    }

    void (async () => {
      try {
        // Get selected body's state relative to scene observer
        const selectedState = await spice.kit.getState({
          target: String(selectedBodyForSpice),
          observer: String(observer),
          at: etSec,
          frame,
        })

        // Position relative to scene origin (usually Sun)
        const positionKm = selectedState.position
        const positionMagnitude = magnitude(positionKm)
        const velocityKmPerSec = selectedState.velocity
        const velocityMagnitude = magnitude(velocityKmPerSec)

        // If focus != selected, compute distance from focus to selected
        let distanceToFocusKm: number | null = null
        let velocityRelToFocusKmPerSec: number | null = null
        let velocityRelToFocusVector: readonly [number, number, number] | null = null

        if (String(selectedBodyForSpice) !== String(focusBodyForSpice)) {
          const relState = await spice.kit.getState({
            target: String(selectedBodyForSpice),
            observer: String(focusBodyForSpice),
            at: etSec,
            frame,
          })
          distanceToFocusKm = magnitude(relState.position)
          velocityRelToFocusKmPerSec = magnitude(relState.velocity)
          velocityRelToFocusVector = relState.velocity
        }

        const nextInfo: BodyInfo = {
          positionKm,
          positionMagnitude,
          velocityKmPerSec,
          velocityMagnitude,
          distanceToFocusKm,
          velocityRelToFocusKmPerSec,
          velocityRelToFocusVector,
          orbitalPeriodSec: orbitalPeriodSec ?? null,
        }

        if (!cancelled) setBodyInfo(nextInfo)
      } catch (err) {
        console.warn('SelectionInspector: error computing body state', err)
        if (!cancelled) setBodyInfo(null)
      }
    })()

    return () => {
      cancelled = true
    }
  }, [selectedBodyForSpice, focusBodyForSpice, spice, etSec, observer, frame, orbitalPeriodSec])

  const focusLabel = focusDefinition?.style.label ?? focusBody
  const isFocused = selectedBody === focusBody

  const naifId = bodyDefinition?.naifIds?.body
  const extras = useMemo(() => getNaifExtras(naifId), [naifId])
  const extrasGroups = useMemo(
    () =>
      buildExtrasGroups(extras ?? {}, {
        orbitalPeriodSec: orbitalPeriodSec ?? null,
        fallbackRadiusKm: bodyDefinition?.style.radiusKm ?? null,
      }),
    [extras, orbitalPeriodSec, bodyDefinition?.style.radiusKm],
  )

  const typeValue = extras?.classification
    ? formatBodyKind(extras.classification)
    : bodyDefinition
      ? formatBodyKind(bodyDefinition.kind)
      : null

  return (
    <div className="selectionInspectorScroll">
      <div className="selectionInspectorBody">
        {!bodyInfo && (
          <div className="selectionInspectorRow">
            <span className="selectionInspectorLabel">State:</span>
            <span className="selectionInspectorValue">{unavailableReason ?? 'Unavailable (missing kernels?)'}</span>
          </div>
        )}

        {/* Basic fields */}
        {/*
          The registry-driven `kind` is a coarse classification. When the NAIF extras dataset
          provides a more specific/authoritative classification, prefer that.
        */}
        {typeValue && (
          <div className="selectionInspectorRow">
            <span className="selectionInspectorLabel">Type:</span>
            <span className="selectionInspectorValue">{typeValue}</span>
          </div>
        )}

        {bodyInfo && bodyInfo.distanceToFocusKm != null && (
          <div className="selectionInspectorRow">
            <span className="selectionInspectorLabel">Distance to {focusLabel}:</span>
            <span className="selectionInspectorValue">{formatDistance(bodyInfo.distanceToFocusKm)}</span>
          </div>
        )}

        {bodyInfo && isFocused && (
          <div className="selectionInspectorRow">
            <span className="selectionInspectorLabel">Distance from {observerLabel}:</span>
            <span className="selectionInspectorValue">{formatDistance(bodyInfo.positionMagnitude)}</span>
          </div>
        )}

        {bodyInfo && bodyInfo.velocityRelToFocusKmPerSec != null && (
          <div className="selectionInspectorRow">
            <span className="selectionInspectorLabel">Velocity:</span>
            <span className="selectionInspectorValue">{formatVelocity(bodyInfo.velocityRelToFocusKmPerSec)}</span>
          </div>
        )}

        {bodyInfo && isFocused && (
          <div className="selectionInspectorRow">
            <span className="selectionInspectorLabel">Orbital velocity:</span>
            <span className="selectionInspectorValue">{formatVelocity(bodyInfo.velocityMagnitude)}</span>
          </div>
        )}

        {/* Advanced fields */}
        {showAdvanced && (
          <>
            {extrasGroups.length > 0 ? (
              <>
                <div className="selectionInspectorDivider" />
                {extrasGroups.map((group, groupIndex) => (
                  <Fragment key={group.title}>
                    {groupIndex > 0 && <div className="selectionInspectorDivider" />}
                    {group.rows.map(({ label, value }) => (
                      <div key={`${group.title}-${label}`} className="selectionInspectorRow">
                        <span className="selectionInspectorLabel">{label}:</span>
                        <span className="selectionInspectorValue">{value}</span>
                      </div>
                    ))}
                  </Fragment>
                ))}
              </>
            ) : (
              <>
                {(bodyDefinition?.style.radiusKm || orbitalPeriodSec) && <div className="selectionInspectorDivider" />}

                {bodyDefinition?.style.radiusKm && (
                  <div className="selectionInspectorRow">
                    <span className="selectionInspectorLabel">Radius:</span>
                    <span className="selectionInspectorValue">{formatRadius(bodyDefinition.style.radiusKm)}</span>
                  </div>
                )}

                {orbitalPeriodSec && (
                  <div className="selectionInspectorRow">
                    <span className="selectionInspectorLabel">Orbital period:</span>
                    <span className="selectionInspectorValue">{formatOrbitalPeriod(orbitalPeriodSec)}</span>
                  </div>
                )}
              </>
            )}

            {bodyInfo && (
              <>
                <div className="selectionInspectorDivider" />

                <div className="selectionInspectorRow">
                  <span className="selectionInspectorLabel">Position (X):</span>
                  <span className="selectionInspectorValue">{formatDistance(bodyInfo.positionKm[0])}</span>
                </div>
                <div className="selectionInspectorRow">
                  <span className="selectionInspectorLabel">Position (Y):</span>
                  <span className="selectionInspectorValue">{formatDistance(bodyInfo.positionKm[1])}</span>
                </div>
                <div className="selectionInspectorRow">
                  <span className="selectionInspectorLabel">Position (Z):</span>
                  <span className="selectionInspectorValue">{formatDistance(bodyInfo.positionKm[2])}</span>
                </div>

                {bodyInfo.velocityRelToFocusVector && (
                  <>
                    <div className="selectionInspectorDivider" />
                    <div className="selectionInspectorRow">
                      <span className="selectionInspectorLabel">Velocity (X):</span>
                      <span className="selectionInspectorValue">
                        {formatVelocity(bodyInfo.velocityRelToFocusVector[0])}
                      </span>
                    </div>
                    <div className="selectionInspectorRow">
                      <span className="selectionInspectorLabel">Velocity (Y):</span>
                      <span className="selectionInspectorValue">
                        {formatVelocity(bodyInfo.velocityRelToFocusVector[1])}
                      </span>
                    </div>
                    <div className="selectionInspectorRow">
                      <span className="selectionInspectorLabel">Velocity (Z):</span>
                      <span className="selectionInspectorValue">
                        {formatVelocity(bodyInfo.velocityRelToFocusVector[2])}
                      </span>
                    </div>
                  </>
                )}
              </>
            )}
          </>
        )}
      </div>
    </div>
  )
}
