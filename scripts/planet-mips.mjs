// A small, scene-independent mip level for the initial frame. Rebuild from
// the same credited source images as the full-size textures.
import { readFileSync } from 'node:fs'
import { PNG } from 'pngjs'
import jpeg from 'jpeg-js'

const unit = (x) => x / 255
const linearize = (x) => (x <= 0.04045 ? x / 12.92 : ((x + 0.055) / 1.055) ** 2.4)
const srgb = (x) => (x <= 0.0031308 ? 12.92 * x : 1.055 * x ** (1 / 2.4) - 0.055)
const byte = (x) => Math.max(0, Math.min(255, Math.round(x * 255)))

function transfer(field) {
  if (field === 'srgb') return { decode: linearize, encode: srgb }
  const identity = (x) => x
  // Both fractional coverage and direct transmission are linear averages.
  if (['opacity', 'transmission', 'linear'].includes(field)) return { decode: identity, encode: identity }
  const depth = field?.opticalDepth
  if (!Number.isFinite(depth) || depth <= 0) throw new Error('Invalid planet map field')
  return { decode: (x) => Math.exp(-depth * x), encode: (x) => -Math.log(x) / depth }
}

/** Area filter for straight sRGB with opacity, or independent packed data fields.
 * Optical depth stores tau / maxTau and conserves normal-incidence transmission.
 */
export function downsamplePlanetMap(image, { width, height, format }) {
  height ??= Math.max(1, Math.round((width * image.height) / image.width))
  if (
    !Number.isInteger(width) ||
    !Number.isInteger(height) ||
    width < 1 ||
    height < 1 ||
    width > image.width ||
    height > image.height ||
    image.data.length !== image.width * image.height * 4
  )
    throw new Error('Expected RGBA pixels and a smaller output size')
  const color = format === 'srgb'
  if (!color && (!Array.isArray(format) || ![3, 4].includes(format.length) || format.includes('srgb')))
    throw new Error('Specify sRGB or one transfer per packed field')
  const channels = (
    color ? ['srgb', 'srgb', 'srgb', 'opacity'] : [format[0], format[1], format[2], format[3] ?? 'linear']
  ).map(transfer)
  const decode = channels.map(({ decode }) => Float64Array.from({ length: 256 }, (_, i) => decode(unit(i))))
  const data = Buffer.alloc(width * height * 4)
  const sum = new Float64Array(4)
  for (let y = 0; y < height; y++) {
    const y0 = (y * image.height) / height,
      y1 = ((y + 1) * image.height) / height
    for (let x = 0; x < width; x++) {
      const x0 = (x * image.width) / width,
        x1 = ((x + 1) * image.width) / width
      sum.fill(0)
      let area = 0
      for (let j = Math.floor(y0); j < y1; j++) {
        const h = Math.min(j + 1, y1) - Math.max(j, y0)
        for (let i = Math.floor(x0); i < x1; i++) {
          const weight = h * (Math.min(i + 1, x1) - Math.max(i, x0))
          const offset = 4 * (j * image.width + i)
          const alpha = decode[3][image.data[offset + 3]]
          const rgbWeight = color ? weight * alpha : weight
          for (let c = 0; c < 3; c++) sum[c] += rgbWeight * decode[c][image.data[offset + c]]
          sum[3] += weight * alpha
          area += weight
        }
      }
      const dest = 4 * (y * width + x)
      for (let c = 0; c < 4; c++) {
        const norm = color && c < 3 ? sum[3] : area
        data[dest + c] = norm ? byte(channels[c].encode(sum[c] / norm)) : 0
      }
    }
  }
  return { width, height, data }
}

export function mip(source, settings) {
  const bytes = readFileSync('public/' + source)
  // 8K 4:4:4 JPEGs can exceed jpeg-js's default allocator limit during decode.
  const image = source.endsWith('.png')
    ? PNG.sync.read(bytes)
    : jpeg.decode(bytes, { maxResolutionInMP: 40, maxMemoryUsageInMB: 896 })
  if (settings) return PNG.sync.write(downsamplePlanetMap(image, settings))

  // Preserve byte-identical first frames for the existing rocky-planet workflow.
  const width = source.includes('earth') ? 320 : 192
  const height = Math.round((width * image.height) / image.width)
  const data = Buffer.alloc(width * height * 4, 255)
  // Average a texel footprint rather than subsampling high frequency detail.
  for (let y = 0; y < height; y++) {
    const bottom = Math.floor(((y + 1) * image.height) / height)
    for (let x = 0; x < width; x++) {
      const right = Math.floor(((x + 1) * image.width) / width)
      let r = 0,
        g = 0,
        b = 0,
        count = 0
      for (let j = Math.floor((y * image.height) / height); j < bottom; j++) {
        for (let i = Math.floor((x * image.width) / width); i < right; i++) {
          const offset = 4 * (j * image.width + i)
          r += image.data[offset]
          g += image.data[offset + 1]
          b += image.data[offset + 2]
          count++
        }
      }
      const offset = 4 * (y * width + x)
      data[offset] = Math.round(r / count)
      data[offset + 1] = Math.round(g / count)
      data[offset + 2] = Math.round(b / count)
    }
  }
  return PNG.sync.write({ width, height, data })
}
