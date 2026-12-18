/** Exercise the offline gallery logic without an internet connection or a GPU. */
const assert = require('node:assert/strict')
const path = require('node:path'),
  fs = require('node:fs')
const root = path.resolve(process.argv[2])
const events = new Map(),
  tags = new Map()
let fills = 0
const checker = {
  setTransform() {},
  fillRect(...a) {
    assert(a.every(Number.isFinite))
    fills++
  },
  fillText(s, x, y) {
    assert(Number.isFinite(x + y))
  },
  lineTo(x, y) {
    assert(Number.isFinite(x + y))
  },
  moveTo(x, y) {
    assert(Number.isFinite(x + y))
  },
  beginPath() {},
  stroke() {},
}
function mock(id) {
  const v = {
    id,
    value: '',
    clientWidth: 1100,
    children: [],
    addEventListener(name, f) {
      events.set(id + '/' + name, f)
    },
    appendChild(el) {
      this.children.push(el)
    },
    setAttribute(n, y) {
      this[n] = y
    },
    getContext() {
      return checker
    },
  }
  tags.set(id, v)
  return v
}
global.document = {
  getElementById: (id) => tags.get(id) || mock(id),
  querySelector: (x) => mock(x),
  createElement: (x) => mock(x),
}
global.window = mock('window')
const get = document.getElementById
for (const [id, value] of Object.entries({ observer: 18, solar: 21, phase: 57, probe: 104123, region: '66500,141500' }))
  get(id).value = value
require(path.join(root, 'profile.js'))
require(path.join(root, 'probe.js'))
assert(fills > 1000)
for (const [region, observer, solar, phase] of [
  ['66500,141500', 18, 18, 0],
  ['132900,134250', 0.05, 26.7, 169],
  ['136100,136770', 90, 0.05, 175],
  ['139500,140900', 1, 1, 75],
]) {
  Object.assign(get('region'), { value: region })
  get('observer').value = observer
  get('solar').value = solar
  get('phase').value = phase
  events.get('region/change')()
  events.get('form/input')()
  for (const offsetX of [650, 1150, -20]) {
    events.get('profile/pointermove')({ offsetX })
    assert(!/NaN|undefined/.test(get('numbers').value))
  }
}
for (const id of ['clear', 'blue']) {
  assert.equal(get(id).children.length, 4)
  for (const btn of get(id).children) {
    btn.onclick()
    assert(fs.existsSync(path.join(root, get(id + 'View').src)))
  }
}
for (const m of fs.readFileSync(path.join(root, 'index.html'), 'utf8').matchAll(/(?:href|src)="([^"#]+)"/g)) {
  assert(fs.existsSync(path.join(root, m[1])), m[1])
}
console.log('Offline plots, four regions, endpoint samples and eight comparison buttons passed.')
