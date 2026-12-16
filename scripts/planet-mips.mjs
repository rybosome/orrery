// A small, scene-independent mip level for the initial frame. Rebuild from
// the same credited source images as the full-size textures.
import { readFileSync } from 'node:fs'
import { PNG } from 'pngjs'
import jpeg from 'jpeg-js'

export function mip(source) {
  const bytes = readFileSync('public/' + source)
  const image = source.endsWith('.png') ? PNG.sync.read(bytes) : jpeg.decode(bytes)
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
