// Arrange ungraded study, render and viewer captures at equal disk diameter.
import { chromium } from '@playwright/test'
import { mkdirSync, readFileSync } from 'node:fs'
import { resolve } from 'node:path'

const [studio, viewer, dest] = process.argv.slice(2)
const studies = 'docs/planet-art/kepler-47c/approved'
const src = (dir, name) => 'data:image/png;base64,' + readFileSync(resolve(dir, name + '.png')).toString('base64')
mkdirSync(dest, { recursive: true })
const browser = await chromium.launch()
const plate = async (name, width, content) => {
  const page = await browser.newPage({ viewport: { width, height: 1200 } })
  await page.setContent(
    `<style>*{box-sizing:border-box}body{margin:0;color:#ecebff;background:#14152a;font:500 18px Arial}main{display:grid;grid-template-columns:repeat(3,1fr);gap:1px;background:#202a2e}section{background:#05090d}header{padding:17px 21px;background:#14152a}span{float:right;font:14px monospace;color:#b9baf0}img{display:block;width:100%}div{background:black;overflow:hidden;position:relative;height:420px}div img{position:absolute;max-width:none}</style><main>${content}</main>`,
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
    globe('C1b', 'APPROVED', studies, 'C1b', 615.23, 627.88, 1151.7, 1254) +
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
    'passage',
    1502,
    cell('C1b-H1', 'APPROVED', studies, 'C1b-H1') +
      cell('Cycles', 'OVERHEAD', studio, 'gap') +
      cell('Orrery', 'OVERHEAD', viewer, 'gap') +
      cell('C1b-L1', 'APPROVED', studies, 'C1b-L1') +
      cell('Cycles', 'ALONG', studio, 'along') +
      cell('Orrery', 'ALONG', viewer, 'along') +
      cell('C1b-L2', 'APPROVED', studies, 'C1b-L2') +
      cell('Cycles', 'ACROSS', studio, 'across') +
      cell('Orrery', 'ACROSS', viewer, 'across'),
  )
} finally {
  await browser.close()
}
