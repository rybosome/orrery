// Arrange ungraded study, render and viewer captures at equal disk diameter.
import { chromium } from '@playwright/test'
import { mkdirSync, readFileSync } from 'node:fs'
import { resolve } from 'node:path'

const [studio, viewer, dest] = process.argv.slice(2)
const studies = 'docs/planet-art/kepler-47b/approved'
const src = (dir, name) => 'data:image/png;base64,' + readFileSync(resolve(dir, name + '.png')).toString('base64')
mkdirSync(dest, { recursive: true })
const browser = await chromium.launch()
const plate = async (name, width, content) => {
  const page = await browser.newPage({ viewport: { width, height: 950 } })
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
    globe('K1', 'APPROVED', studies, 'K1', 611.97, 626.16, 1183.45, 1254) +
      globe('Cycles', 'NEUTRAL', studio, 'neutral', 320, 320, 576, 640) +
      globe(
        'Orrery',
        'SCENE LIGHT',
        viewer,
        'matched',
        720,
        450,
        866 / Math.tan((25 * Math.PI) / 180) / Math.sqrt(4.3 ** 2 - 1),
        1440,
      ),
  )
  await plate(
    'crossing',
    1502,
    cell('H1', 'APPROVED', studies, 'H1') +
      cell('Cycles', 'OVERHEAD', studio, 'crossing') +
      cell('Orrery', 'OVERHEAD', viewer, 'crossing') +
      cell('L2', 'APPROVED', studies, 'L2') +
      cell('Cycles', 'RAKING KEY', studio, 'raking') +
      cell('Orrery', 'DAYLIGHT', viewer, 'low'),
  )
} finally {
  await browser.close()
}
