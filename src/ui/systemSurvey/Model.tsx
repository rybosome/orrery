import kepler from '../../../custom-kernels/kepler-47/research/results/states.csv?raw'
import trappist from '../../../custom-kernels/trappist-1/research/results/candidate-states.csv?raw'
import { systems } from './worlds.js'

// Take a snapshot from the initial conditions of the published fits. Only
// relative positions are shown, so each table keeps its own distance unit.
function project(csv: string) {
  const [header, ...rows] = csv
    .trim()
    .split(/\r?\n/)
    .map((r) => r.split(','))
  const x = header.indexOf('x'),
    z = header.indexOf('z')
  const points = rows.map((row) => ({ name: row[0], x: Number(row[x]), y: -Number(row[z]) }))
  const scale = 106 / Math.max(...points.map((p) => Math.hypot(p.x, p.y)))
  return points.map((p) => ({ ...p, x: p.x * scale, y: p.y * scale }))
}
const snapshots = { 'trappist-1': project(trappist), 'kepler-47': project(kepler) }

/** One orbital-plane projection paired with the physical dimensions of each world. */
export function Model({ scene }: { scene: keyof typeof systems }) {
  const { modelTitle, modeled, modelColumn, modelCaption, worlds } = systems[scene]
  const starCount = snapshots[scene].length - worlds.length
  return (
    <>
      <h3>{modelTitle}</h3>
      <p className="guideIntro">{modeled}</p>
      <figure className="modelFigure">
        <svg
          viewBox="-120 -120 240 240"
          role="img"
          aria-label="Planet and star positions at the start of the orbital calculation, viewed from above"
        >
          {snapshots[scene].slice(starCount).map(({ x, y, name }) => (
            <circle key={name} r={Math.hypot(x, y)} stroke="#276446" fill="none" />
          ))}
          {snapshots[scene].map(({ x, y, name }, i) => (
            <g key={name}>
              <circle
                cx={x}
                cy={y}
                r={i < starCount ? 4 : 3}
                fill={i < starCount ? 'var(--phosphor-bright)' : 'currentColor'}
              />
              {i < starCount && starCount > 1 && (
                <text x={x} y={y + (i === 0 ? -9 : 17)} textAnchor="middle" fill="var(--phosphor-bright)">
                  {name}
                </text>
              )}
              {i >= starCount && (
                <text x={x + (x > 0 ? 6 : -6)} y={y + 4} textAnchor={x > 0 ? 'start' : 'end'} fill="currentColor">
                  {name}
                </text>
              )}
            </g>
          ))}
        </svg>
        <div className="modelDetails">
          <table>
            <thead>
              <tr>
                <th>Planet</th>
                <th>Orbit (days)</th>
                <th>Radius (km)</th>
                <th>{modelColumn}</th>
              </tr>
            </thead>
            <tbody>
              {worlds.map((world) => (
                <tr key={world.id}>
                  <th scope="row">{world.letter}</th>
                  <td>{world.periodDays.toFixed(2)}</td>
                  <td>{Math.round(world.radiusKm).toLocaleString('en-US')}</td>
                  <td>{world.modelComparison}</td>
                </tr>
              ))}
            </tbody>
          </table>
          <p>{modelCaption}</p>
        </div>
        <figcaption>
          View from above. Rings show distances from the center of mass at one instant. Dots are enlarged.
        </figcaption>
      </figure>
    </>
  )
}
