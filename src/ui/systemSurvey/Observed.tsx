import { Sources } from '../ResearchPanel.js'
import { keplerSequence, october2017, systems, type SurveySystem } from './worlds.js'

const { days } = october2017
const sequence = { start: keplerSequence[0].position, end: keplerSequence.at(-1)!.position }

/** Both timelines use measured midpoints. The inset only rescales the selected five days. */
function Timeline({
  system,
  highlight,
  closeUp = false,
}: {
  system: SurveySystem
  highlight: { start: number; end: number }
  closeUp?: boolean
}) {
  const { start, end } = highlight
  const total = system.worlds.reduce((n, world) => n + world.timings.length, 0)
  return (
    <figure className="transits">
      <figcaption>{closeUp ? '9–13 October 2017' : `Full record · ${total} transits`}</figcaption>
      {system.worlds.map(({ letter, timings }) => {
        const points = closeUp ? timings.filter((t) => t >= start && t < end) : timings
        return (
          <div className="transitRow" key={letter}>
            <strong>{letter}</strong>
            <svg width="100%" height="100%" aria-hidden="true">
              {closeUp ? (
                <>
                  <rect x="60%" width="20%" height="100%" fill="var(--active-bg)" />
                  {days.map((day, i) => (
                    <line key={day} x1={i * 20 + '%'} x2={i * 20 + '%'} y2="100%" stroke="var(--rule)" />
                  ))}
                </>
              ) : (
                <rect x={start * 100 + '%'} width={(end - start) * 100 + '%'} height="100%" fill="var(--active-bg)" />
              )}
              <line x2="100%" y1="50%" y2="50%" stroke="var(--rule)" />
              {points.map((time) => {
                const x = (closeUp ? (time - start) / (end - start) : time) * 100 + '%'
                const selected = closeUp || (time >= start && time <= end)
                return (
                  <line
                    key={time}
                    className={closeUp ? 'detailMark' : 'transitMark'}
                    x1={x}
                    x2={x}
                    y1="26%"
                    y2="74%"
                    stroke={selected ? 'var(--phosphor-bright)' : 'currentColor'}
                    strokeWidth={selected ? 2 : 1}
                  />
                )
              })}
            </svg>
            <span>
              {points.length}
              <span className="sr-only"> measured transits</span>
            </span>
          </div>
        )
      })}
      <div className="timingDates">
        {closeUp ? (
          days.map((day) => <span key={day}>{day}</span>)
        ) : (
          <>
            <span>{system.timingStart}</span>
            <span>{system.timingEnd}</span>
          </>
        )}
      </div>
    </figure>
  )
}

function Durations() {
  const longest = Math.max(...keplerSequence.map((event) => event.hours))
  return (
    <figure className="durations">
      <figcaption>Planet b · measured duration</figcaption>
      {keplerSequence.map(({ date, hours, error }) => (
        <div key={date}>
          <span>{date}</span>
          <strong>
            {hours.toFixed(1)} ± {error.toFixed(1)} h
          </strong>
          <span className="timingTrack" aria-hidden="true">
            <span style={{ width: (100 * hours) / longest + '%' }} />
          </span>
        </div>
      ))}
      <p>± shows the uncertainty in each estimate.</p>
    </figure>
  )
}

/** Pair the full observing record with a closer look at one sequence of transits. */
export function Observed({ scene }: { scene: keyof typeof systems }) {
  const system = systems[scene]
  const trappist = scene === 'trappist-1'
  return (
    <>
      <h3>{system.observationsTitle}</h3>
      <p className="guideIntro">{system.observed}</p>
      <div className="observedFigures">
        <Timeline system={system} highlight={trappist ? october2017 : sequence} />
        {trappist ? <Timeline system={system} highlight={october2017} closeUp /> : <Durations />}
      </div>
      <p className="guideCaption">Each mark shows a transit midpoint. Numbers at right count transits by planet.</p>
      <Sources links={system.observationSources} />
    </>
  )
}
