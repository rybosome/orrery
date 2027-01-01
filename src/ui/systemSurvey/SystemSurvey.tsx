import { useEffect, useId, useLayoutEffect, useRef, useState, type KeyboardEvent } from 'react'
import { ResearchPanel, Sources } from '../ResearchPanel.js'
import { project, systems, type SurveySystem, type World } from './worlds.js'
import { Model } from './Model.js'
import './systemSurvey.css'

export type SurveyRequest = { scene: keyof typeof systems } & (
  | { from: 'Inspector'; body: string }
  | { from: 'Atlas' | 'Sky'; body?: never }
)
const tabs = ['Overview', 'Observed', 'Modeled', 'Imagined', 'Field guide'] as const
type Tab = (typeof tabs)[number]

function portrait(scene: SurveyRequest['scene'], world: World) {
  return import.meta.env.BASE_URL + 'static/compare/' + scene + world.letter + '.jpg'
}

function Overview({ scene }: Pick<SurveyRequest, 'scene'>) {
  const { overview, worlds } = systems[scene]
  const { check } = overview
  const sections = {
    Observations: overview.observations,
    Reconstruction: overview.reconstruction,
    Interpretation: overview.interpretation,
  }
  const [selected, setSelected] = useState(1)
  const { seconds, counts } = check.windows[selected]
  const matches = counts.reduce((sum, n) => sum + n, 0)
  const total = worlds.reduce((sum, world) => sum + world.timings.length, 0)
  const interval = seconds < 60 ? seconds + ' seconds' : seconds === 60 ? '1 minute' : seconds / 60 + ' minutes'
  return (
    <div className="guideOverview">
      <div className="overviewNotes">
        {Object.entries(sections).map(([heading, { text, sources }]) => (
          <section key={heading}>
            <h3>{heading}</h3>
            <p>{text}</p>
            <Sources links={sources} />
          </section>
        ))}
      </div>
      <section className="timingCheck" aria-labelledby="timingCheckTitle">
        <h3 id="timingCheckTitle">How close was the model?</h3>
        <p className="timingResult" aria-live="polite" aria-atomic="true">
          For{' '}
          <strong>
            {matches} of {total} transits
          </strong>
          , the model placed the midpoint within <strong>{interval}</strong> of the measured time.
        </p>
        <div className="timingChoices" role="group" aria-label="Timing window">
          {check.windows.map(({ seconds }, i) => (
            <button type="button" key={seconds} aria-pressed={selected === i} onClick={() => setSelected(i)}>
              {seconds < 60 ? seconds + ' sec' : seconds / 60 + ' min'}
            </button>
          ))}
        </div>
        <figure aria-label={'Transits within ' + interval + ' by planet'}>
          <ol>
            {worlds.map((world, i) => (
              <li key={world.id}>
                <img src={portrait(scene, world)} width="24" height="24" alt="" />
                <strong>{world.letter}</strong>
                <span className="timingTrack" aria-hidden="true">
                  <span style={{ width: (counts[i] / world.timings.length) * 100 + '%' }} />
                </span>
                <span>
                  {counts[i]} of {world.timings.length}
                </span>
              </li>
            ))}
          </ol>
        </figure>
        <p>{check.text}</p>
        <Sources links={check.sources} />
      </section>
    </div>
  )
}

function Observed({ system }: { system: SurveySystem }) {
  return (
    <>
      <h3>{system.observationsTitle}</h3>
      <p className="guideIntro">{system.observed}</p>
      <figure className="transits">
        <figcaption>Each mark is a measured transit. Counts are at right.</figcaption>
        {system.worlds.map(({ letter, timings }) => (
          <div className="transitRow" key={letter}>
            <strong>{letter}</strong>
            <svg width="100%" height="18" aria-hidden="true">
              <line x2="100%" y1="9" y2="9" stroke="var(--rule)" />
              {timings.map((time) => {
                const x = time * 100 + '%'
                return <line key={time} className="transitMark" x1={x} x2={x} y1="1" y2="17" stroke="currentColor" />
              })}
            </svg>
            <span>
              {timings.length}
              <span className="sr-only"> measured transits</span>
            </span>
          </div>
        ))}
        <div className="timingDates">
          <span>{system.timingStart}</span>
          <span>{system.timingEnd}</span>
        </div>
      </figure>
      <Sources links={system.overview.observations.sources} />
    </>
  )
}

function Imagined({ scene, read }: { scene: SurveyRequest['scene']; read: (id: string) => void }) {
  const { name, worlds } = systems[scene]
  const max = Math.max(...worlds.map((w) => w.radiusKm))
  return (
    <>
      <h3>{scene === 'trappist-1' ? 'Seven imagined landscapes' : 'Three imagined skies'}</h3>
      <div className="worldsLineup">
        {worlds.map((world) => (
          <button
            type="button"
            key={world.id}
            aria-label={`Read about ${name} ${world.letter}`}
            aria-describedby={'summary-' + world.id}
            onClick={() => read(world.id)}
          >
            <span className="worldPortrait">
              <img src={portrait(scene, world)} alt="" style={{ width: (100 * world.radiusKm) / max + '%' }} />
            </span>
            <span className="worldLetter">{world.letter}</span>
            <span className="worldText" id={'summary-' + world.id}>
              <strong>{world.title}</strong>
              <span>{world.summary}</span>
            </span>
          </button>
        ))}
      </div>
      <p className="guideCaption">
        Relative sizes, from the innermost planet out. Select a world to open its field guide.
      </p>
      <Sources links={[{ label: 'Art studies', url: `${project}/docs/planet-art/${scene}.md` }]} />
    </>
  )
}

function FieldGuide({
  scene,
  entry,
  onEntry,
}: {
  scene: SurveyRequest['scene']
  entry: string
  onEntry: (id: string) => void
}) {
  const { name, worlds, star } = systems[scene]
  const world = worlds.find((w) => w.id === entry)
  const research = world?.research ?? star
  const nav = useRef<HTMLElement>(null)
  useEffect(() => {
    nav.current?.querySelector('[aria-current]')?.scrollIntoView({ block: 'nearest' })
  }, [entry])
  if (!research) return null
  const artSource = world && {
    label: 'Behind the artwork',
    url: `${project}/docs/planet-art/${scene}${world.letter}/README.md`,
  }
  return (
    <div className="fieldGuide">
      <nav ref={nav} aria-label="Field guide entries">
        {worlds.map((w) => (
          <button
            type="button"
            key={w.id}
            aria-label={name + ' ' + w.letter + ' · ' + w.title}
            aria-current={w === world ? 'page' : undefined}
            onClick={() => onEntry(w.id)}
          >
            <img src={portrait(scene, w)} width="30" height="30" alt="" />
            <b>{w.letter}</b>
            <span>{w.title}</span>
          </button>
        ))}
        {star && (
          <button
            type="button"
            aria-label="Star and system"
            aria-current={!world ? 'page' : undefined}
            onClick={() => onEntry('star')}
          >
            <b aria-hidden="true">☼</b>
            <span>Star &amp; system</span>
          </button>
        )}
      </nav>
      <article key={entry} aria-live="polite" aria-label={world ? name + ' ' + world.letter : name} tabIndex={0}>
        <header>
          {world && <img src={portrait(scene, world)} alt="" width="80" height="80" />}
          <div>
            <div className="guideCaption">
              {name}
              {world && ' ' + world.letter}
            </div>
            <h2>{world?.title ?? 'Star & system'}</h2>
            {world && (
              <div className="guideCaption">
                {world.timings.length} transits · {world.periodDays.toFixed(2)} days per orbit
              </div>
            )}
          </div>
        </header>
        <ResearchPanel research={research} artSource={artSource} />
      </article>
    </div>
  )
}

/** Both entry points share one reader. Browsing never changes the camera, clock or inspected body. */
export default function SystemSurvey({ scene, from, body, onClose }: SurveyRequest & { onClose: () => void }) {
  const system = systems[scene]
  const [tab, setTab] = useState<Tab>(body ? 'Field guide' : 'Overview')
  const [entry, setEntry] = useState(body ?? system.worlds[0].id)
  const id = useId()
  const dialog = useRef<HTMLDialogElement>(null)
  const tabButtons = useRef<(HTMLButtonElement | null)[]>([])
  useLayoutEffect(() => {
    const node = dialog.current!
    node.showModal()
    return () => node.close()
  }, [])

  function select(t: Tab) {
    setTab(t)
    tabButtons.current[tabs.indexOf(t)]?.focus({ preventScroll: true })
  }
  function move(event: KeyboardEvent<HTMLDivElement>) {
    const idx = tabs.indexOf(tab)
    switch (event.key) {
      case 'ArrowLeft':
        select(tabs[(idx + tabs.length - 1) % tabs.length])
        break
      case 'ArrowRight':
        select(tabs[(idx + 1) % tabs.length])
        break
      case 'Home':
        select(tabs[0])
        break
      case 'End':
        select(tabs[tabs.length - 1])
        break
      default:
        return
    }
    event.preventDefault()
  }

  return (
    <dialog
      ref={dialog}
      aria-label={'System survey · ' + system.name}
      className="systemSurvey"
      onCancel={(event) => {
        event.preventDefault()
        onClose()
      }}
      onClick={(event) => {
        if (event.target !== event.currentTarget) return
        const bounds = event.currentTarget.getBoundingClientRect()
        if (
          event.clientX < bounds.left ||
          event.clientX > bounds.right ||
          event.clientY < bounds.top ||
          event.clientY > bounds.bottom
        )
          onClose()
      }}
    >
      <header className="guideBar">
        <button type="button" onClick={onClose}>
          <span aria-hidden="true">‹</span> {from}
        </button>
        <span>System survey</span>
        <button type="button" aria-label="Close system survey" onClick={onClose}>
          ×
        </button>
      </header>
      <div className="guideHead">
        <h2>{system.name}</h2>
        <div role="tablist" aria-label="System survey" onKeyDown={move}>
          {tabs.map((title, i) => (
            <button
              key={title}
              type="button"
              className="btn"
              role="tab"
              ref={(el) => {
                tabButtons.current[i] = el
              }}
              id={id + '-' + i}
              tabIndex={tab === title ? 0 : -1}
              aria-selected={tab === title}
              aria-controls={id}
              onClick={() => select(title)}
            >
              {title}
            </button>
          ))}
        </div>
      </div>
      <div
        key={tab}
        className="guideBody"
        id={id}
        role="tabpanel"
        aria-labelledby={id + '-' + tabs.indexOf(tab)}
        tabIndex={tab === 'Field guide' ? undefined : 0}
      >
        {tab === 'Overview' && <Overview scene={scene} />}
        {tab === 'Observed' && <Observed system={system} />}
        {tab === 'Modeled' && (
          <>
            <Model scene={scene} />
            <Sources links={system.overview.reconstruction.sources} />
          </>
        )}
        {tab === 'Imagined' && (
          <Imagined
            scene={scene}
            read={(next) => {
              setEntry(next)
              select('Field guide')
            }}
          />
        )}
        {tab === 'Field guide' && <FieldGuide scene={scene} entry={entry} onEntry={setEntry} />}
      </div>
    </dialog>
  )
}
