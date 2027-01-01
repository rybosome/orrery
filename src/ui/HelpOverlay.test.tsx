import { renderToStaticMarkup } from 'react-dom/server'
import { describe, expect, it } from 'vitest'

import type { SceneDefinition } from '../scenes/sceneDefinition.js'
import { KEPLER47_SCENE } from '../scenes/kepler47.js'
import { SOL_SCENE } from '../scenes/sol.js'
import { TRAPPIST1_SCENE } from '../scenes/trappist1.js'
import { formatSceneTimeRange, HelpOverlay, summarizeSceneBodies } from './HelpOverlay.js'

describe('HelpOverlay helpers', () => {
  it('summarizes star, planets, and moons with natural pluralization', () => {
    expect(summarizeSceneBodies(SOL_SCENE)).toBe('Sun, 8 planets, and 1 moon')
    expect(summarizeSceneBodies(TRAPPIST1_SCENE)).toBe('TRAPPIST-1 and 7 planets')

    const singleBodyScene: SceneDefinition = {
      ...SOL_SCENE,
      bodies: SOL_SCENE.bodies.filter((b) => b.id === 'SUN' || b.id === 'EARTH' || b.id === 'MOON'),
    }
    expect(summarizeSceneBodies(singleBodyScene)).toBe('Sun, 1 planet, and 1 moon')
  })

  it('formats UTC time coverage as an inclusive date range', () => {
    expect(formatSceneTimeRange(SOL_SCENE.time)).toBe('1950-01-01 to 2050-01-01 UTC')
    expect(formatSceneTimeRange(TRAPPIST1_SCENE.time)).toBe('2015-09-18 to 2019-10-28 UTC')
  })
})

describe('HelpOverlay', () => {
  it('renders nothing when closed', () => {
    const html = renderToStaticMarkup(<HelpOverlay isOpen={false} definition={SOL_SCENE} onClose={() => {}} />)
    expect(html).toBe('')
  })

  it('renders scene-specific help for Sol without stale copy', () => {
    const html = renderToStaticMarkup(<HelpOverlay isOpen={true} definition={SOL_SCENE} onClose={() => {}} />)

    expect(html).toContain('Orrery Help')
    expect(html).toContain('Sol (our system)')
    expect(html).toContain('ATLAS')
    expect(html).toContain('Sun, 8 planets, and 1 moon')
    expect(html).toContain('1950-01-01 to 2050-01-01 UTC')
    expect(html).toContain('J2000')
    expect(html).toContain('Face the star')
    expect(html).toContain('Selection Inspector')
    expect(html).toContain('Create snapshot URL')

    expect(html).toContain('<strong>Inspect</strong>')
    expect(html).toContain('orange diamond in the sky')
    expect(html).toContain('<strong>Travel</strong>')
    const overviewHeadings = ['Observations', 'Reconstruction', 'Interpretation']
    const surveyTabs = ['Overview', 'Observed', 'Modeled', 'Imagined', 'Field guide']
    for (const label of ['System survey', ...surveyTabs, ...overviewHeadings]) {
      expect(html).toContain(`<strong>${label}</strong>`)
    }
    expect(html).not.toContain('+ → Field guide')
    expect(html).not.toContain('Research &amp; art')
    expect(html).not.toContain('coming in a future update')
    expect(html).not.toContain('Sun size')
    expect(html).not.toContain('Planet size')
    expect(html).not.toContain('demo interface')
  })

  it('keeps Sol imagery, limitations and source links together under credits', () => {
    const html = renderToStaticMarkup(<HelpOverlay isOpen definition={SOL_SCENE} onClose={() => {}} />)

    expect(html).toContain('<summary>Sources &amp; credits</summary>')
    expect(html).toContain('Akatsuki ultraviolet')
    expect(html).toContain('The cloud pattern does not evolve.')
    for (const { research } of SOL_SCENE.bodies) {
      if (!research) continue
      expect(html).toContain(`<summary>${research.artworkLabel}</summary>`)
      for (const source of [...research.observationSources, ...research.modelSources]) {
        expect(html).toContain(`href="${source.url}"`)
      }
    }
  })

  it('renders scene-specific help and research guidance for TRAPPIST-1', () => {
    const html = renderToStaticMarkup(<HelpOverlay isOpen={true} definition={TRAPPIST1_SCENE} onClose={() => {}} />)

    expect(html).toContain('TRAPPIST-1')
    expect(html).toContain('TRAPPIST-1 and 7 planets')
    expect(html).toContain('2015-09-18 to 2019-10-28 UTC')
    expect(html).toContain('TRAPPIST1_AGOL')
    expect(html).toContain('frames TRAPPIST-1')
    expect(html).toContain('<strong>Inspect</strong>')
    expect(html).toContain('the star or any planet')
    expect(html).toContain('+ → Field guide')
    expect(html).toContain('System survey')
    expect(html).not.toContain('<summary>Sources &amp; credits</summary>')
  })

  it('points to planet entries only for the Kepler-47 field guide', () => {
    const html = renderToStaticMarkup(<HelpOverlay isOpen definition={KEPLER47_SCENE} onClose={() => {}} />)

    expect(html).toContain('For any planet')
    expect(html).toContain('diamonds stay separate')
    expect(html).toContain('Thin lines point to their true positions')
    expect(html).toContain('+ → Field guide')
    expect(html).toContain('System survey')
    expect(html).not.toContain('the star or any planet')
    expect(html).not.toContain('<summary>Sources &amp; credits</summary>')
  })
})
