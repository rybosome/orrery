// Arrange ungraded study, render and viewer captures at equal disk diameter.
import { chromium } from '@playwright/test'
import { mkdirSync, readFileSync } from 'node:fs'
import { resolve } from 'node:path'

const [studio, viewer, dest] = process.argv.slice(2)
const studies = 'docs/planet-art/kepler-47d/approved'
const src = (dir, name) => 'data:image/png;base64,' + readFileSync(resolve(dir, name + '.png')).toString('base64')
mkdirSync(dest, { recursive: true })
const browser = await chromium.launch()
const plate = async (name, width, content) => {
  const page = await browser.newPage({ viewport: { width, height: 1200 } })
  await page.setContent(
    `<style>*{box-sizing:border-box}body{margin:0;color:#fbebce;background:#10161a;font:500 18px Arial}main{display:grid;grid-template-columns:repeat(3,1fr);gap:1px;background:#202a2e}section{background:#05090d}header{padding:17px 21px;background:#10161a}span{float:right;font:14px monospace;color:#a4c5c8}img{display:block;width:100%}div{background:black;overflow:hidden;position:relative;height:420px}div img{position:absolute;max-width:none}</style><main>${content}</main>`,
  )
  await page.locator('main').screenshot({ path: resolve(dest, name + '.jpg'), quality: 95 })
  await page.close()
}
function globe(label, station, dir, file, cx, cy, diameter, width) {
  const k = 378 / diameter
  return `<section><header><span>${station}</span>${label}</header><div><img src="${src(dir, file)}" style="width:${width * k}px;left:${210 - cx * k}px;top:${210 - cy * k}px"></div></section>`
}
function cell(label, station, dir, file) {
  return `<section><header><span>${station}</span>${label}</header><img src="${src(dir, file)}"></section>`
}
try {
  await plate(
    'benchmark',
    1262,
    globe('D3b-3', 'APPROVED 48°', studies, 'D3b-3', 622.34, 624.3, 1181.84, 1254) +
      globe('Cycles', 'NEUTRAL 48°', studio, 'study', 480, 480, 864, 960) +
      globe(
        'Orrery',
        'DAYLIGHT 45°',
        viewer,
        'matched',
        720,
        450,
        866 / Math.tan((25 * Math.PI) / 180) / Math.sqrt(4.3 ** 2 - 1),
        1440,
      ),
  )
  await plate(
    'junction',
    1502,
    cell('D3b-3R', 'APPROVED', studies, 'D3b-3R') +
      cell('Cycles', 'INNER TURN', studio, 'bend') +
      cell('Orrery', 'INNER TURN', viewer, 'bend') +
      cell('D3b-3L1', 'APPROVED', studies, 'D3b-3L1') +
      cell('Cycles', 'ALONG', studio, 'along') +
      cell('Orrery', 'ALONG', viewer, 'along') +
      cell('D3b-3L2', 'APPROVED', studies, 'D3b-3L2') +
      cell('Cycles', 'ACROSS', studio, 'across') +
      cell('Orrery', 'T − 2 HOURS', viewer, 'raking'),
  )
} finally {
  await browser.close()
}
