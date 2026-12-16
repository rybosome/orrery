import type { BodyResearch, ResearchSource } from '../scenes/sceneDefinition.js'

function Sources({ links }: { links: readonly ResearchSource[] }) {
  return (
    <div className="researchLinks">
      {links.map(({ url, label }) => (
        <a key={url} href={url} target="_blank" rel="noopener noreferrer">
          {label} <span aria-hidden="true">↗</span>
          <span className="sr-only"> (opens in a new tab)</span>
        </a>
      ))}
    </div>
  )
}

/** Keep the three levels of evidence together so a reader can compare them. */
export function ResearchPanel({ research }: { research: BodyResearch }) {
  return (
    <div className="researchPanel">
      <section>
        <h3>Observations</h3>
        <p>{research.observations}</p>
        <Sources links={research.observationSources} />
      </section>
      <section>
        <h3>Model &amp; assumptions</h3>
        <p>{research.assumptions}</p>
        <Sources links={research.modelSources} />
      </section>
      <section className="researchInterpretation">
        <h3>Speculative interpretation</h3>
        <p>{research.interpretation}</p>
      </section>
    </div>
  )
}
