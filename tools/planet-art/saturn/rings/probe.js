;(() => {
  'use strict'
  const get = (id) => document.getElementById(id)
  const bytes = Uint8Array.from(atob(window.ringSamples), (c) => c.charCodeAt(0))
  const tau = new DataView(bytes.buffer, 0, 150000)
  const depth = (i) => 10 * (tau.getUint16(i * 2, true) / 65535) ** 2
  const rgb = (i, c) => bytes[150000 + 3 * i + c] / 255
  const lut = new Float64Array(75000 * 3)
  const canvas = get('profile'),
    pen = canvas.getContext('2d')
  const probe = get('probe')
  const clamp = (n) => Math.min(1, Math.max(0, n))
  const smooth = (x) => clamp(x) ** 2 * (3 - 2 * clamp(x))
  const toSRGB = (n) => Math.round(255 * clamp(n < 0.0031308 ? 12.92 * n : 1.055 * n ** (1 / 2.4) - 0.055))
  const region = () => get('region').value.split(',').map(Number)
  const number = (n) => Math.round(n).toLocaleString('en-US')
  let width = 1000,
    left = 68,
    plot = 930
  function sample() {
    const rad = (id) => {
      const value = +get(id).value
      get(id + 'Value').value = value.toFixed(2) + '°'
      return (value * Math.PI) / 180
    }
    const m = Math.sin(rad('observer')),
      s = Math.sin(rad('solar')),
      a = rad('phase')
    const x = (1 - Math.cos(a)) / 2
    const back =
      0.265 + 0.39 * Math.exp(-1.28 * a) + 0.12 * Math.exp(-30 * a) - 0.217 * smooth((x - 0.29) / 0.66) + 0.12 * x ** 80
    const dust = 0.19 + 0.1 * (1 - x) ** 4 + 0.4 * x ** 4 + 4 * x ** 18
    for (let i = 0; i < 75000; i++) {
      const d = depth(i),
        T = Math.exp(-d / m),
        T0 = Math.exp(-d / s)
      const P = i < 7991 || i >= 70270 ? dust : back
      const R = (s / (m + s)) * (1 - T * T0)
      const through = Math.abs(m - s) < 1e-8 ? (d / m) * T : (s * (T - T0)) / (m - s)
      lut[3 * i] = T
      lut[3 * i + 1] = R * P * (1 + 0.15 * (1 - T0))
      lut[3 * i + 2] =
        through * P +
        R * (1 - T0) * (0.002 + 0.088 * (0.4 + 0.6 * Math.sqrt(Math.min(1, s / 0.4))) * Math.exp(-d) * (1 - T))
    }
  }
  function paint() {
    const [lo, hi] = region(),
      ratio = window.devicePixelRatio || 1
    width = canvas.clientWidth
    canvas.width = Math.round(width * ratio)
    canvas.height = Math.round(310 * ratio)
    pen.setTransform(ratio, 0, 0, ratio, 0, 0)
    plot = Math.max(1, Math.floor(width - left - 10))
    pen.fillStyle = '#05080d'
    pen.fillRect(0, 0, width, 310)
    pen.font = '12px system-ui'
    pen.textAlign = 'right'
    pen.fillStyle = '#c8d0da'
    for (const [name, y] of [
      ['Lit', 42],
      ['Unlit', 103],
      ['100%', 157],
      ['0%', 269],
    ])
      pen.fillText(name, left - 12, y)
    pen.strokeStyle = '#29323c'
    for (const y of [153, 210, 267]) {
      pen.beginPath()
      pen.moveTo(left, y)
      pen.lineTo(left + plot, y)
      pen.stroke()
    }
    let T = [],
      d = []
    for (let j = 0; j < plot; j++) {
      const start = lo - 66500 + ((hi - lo) * j) / plot,
        end = start + (hi - lo) / plot
      const a = [0, 0, 0],
        b = [0, 0, 0]
      let tm = 0,
        dm = 0
      for (let i = Math.floor(start); i < Math.min(75000, Math.ceil(end)); i++) {
        const w = (Math.min(i + 1, end) - Math.max(i, start)) / (end - start)
        tm += lut[i * 3] * w
        dm += depth(i) * w
        for (let c = 0; c < 3; c++) {
          a[c] += lut[i * 3 + 1] * rgb(i, c) * w
          b[c] += lut[i * 3 + 2] * rgb(i, c) * w
        }
      }
      for (const [v, y] of [
        [a, 12],
        [b, 73],
      ]) {
        pen.fillStyle = 'rgb(' + v.map((q) => toSRGB(q * 1.185)).join(',') + ')'
        pen.fillRect(left + j, y, 1.05, 55)
      }
      T.push(tm)
      d.push(dm / 9)
    }
    for (const [samples, color] of [
      [d, '#eac691'],
      [T, '#93c8db'],
    ]) {
      pen.beginPath()
      pen.strokeStyle = color
      samples.forEach((value, i) => pen.lineTo(left + i + 0.5, 267 - 114 * value))
      pen.stroke()
    }
    pen.fillStyle = '#a9b4bd'
    const ticks = Math.min(8, Math.max(1, Math.floor(plot / 100)))
    for (let i = 0; i <= ticks; i++) {
      pen.textAlign = i === 0 ? 'left' : i === ticks ? 'right' : 'center'
      pen.fillText(number(lo + ((hi - lo) * i) / ticks), left + (plot * i) / ticks, 293)
    }
    const j = +probe.value - 66500
    pen.strokeStyle = '#ffffffa8'
    const p = left + ((+probe.value + 0.5 - lo) / (hi - lo)) * plot
    pen.beginPath()
    pen.moveTo(p, 8)
    pen.lineTo(p, 270)
    pen.stroke()
    get('numbers').value =
      number(+probe.value) +
      ' km  ·  τ ' +
      depth(j).toFixed(5) +
      '  ·  ' +
      (lut[j * 3] * 100).toFixed(2) +
      '% transmitted  ·  green response ' +
      (rgb(j, 1) * lut[j * 3 + 1]).toFixed(5) +
      ' lit, ' +
      (rgb(j, 1) * lut[j * 3 + 2]).toFixed(5) +
      ' unlit'
  }
  document.querySelector('form').addEventListener('input', () => {
    sample()
    paint()
  })
  get('region').addEventListener('change', () => {
    const [lo, hi] = region()
    probe.min = lo
    probe.max = hi - 1
    probe.value = Math.floor((lo + hi) / 2)
    paint()
  })
  probe.addEventListener('input', paint)
  canvas.addEventListener('pointermove', (e) => {
    const [lo, hi] = region()
    probe.value = Math.min(hi - 1, Math.floor(lo + clamp((e.offsetX - left) / plot) * (hi - lo)))
    paint()
  })
  for (const [id, key] of [
    ['clear', 'PIA07559'],
    ['blue', 'PIA12590'],
  ]) {
    const holder = get(id)
    for (const [label, what] of [
      ['Combined', 'prediction'],
      ['Single scattering', 'single'],
      ['Multiple scattering', 'multiple'],
      ['Detector', 'detector'],
    ]) {
      const b = document.createElement('button')
      b.textContent = label
      b.setAttribute('aria-pressed', what === 'prediction')
      b.onclick = () => {
        Array.from(holder.children).forEach((btn) => btn.setAttribute('aria-pressed', b === btn))
        get(id + 'View').src = 'photometry/' + key + '-' + what + '.png'
      }
      holder.appendChild(b)
    }
  }
  window.addEventListener('resize', paint)
  sample()
  paint()
})()
