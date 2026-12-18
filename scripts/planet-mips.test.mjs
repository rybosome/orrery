import { describe, expect, it } from 'vitest'
import { downsamplePlanetMap } from './planet-mips.mjs'

function strip(pixels, format, width = 1) {
  const image = { data: Uint8Array.from(pixels.flat()), width: pixels.length, height: 1 }
  return [...downsamplePlanetMap(image, { width, format }).data]
}

describe('planet map filtering', () => {
  it('averages sRGB in linear light', () => {
    expect(
      strip(
        [
          [255, 255, 255, 255],
          [0, 0, 0, 255],
        ],
        'srgb',
      ),
    ).toEqual([188, 188, 188, 255])
  })

  it('preserves opacity without transferring color through transparent pixels', () => {
    expect(
      strip(
        [
          [240, 156, 53, 255],
          [0, 0, 255, 0],
        ],
        'srgb',
      ),
    ).toEqual([240, 156, 53, 128])
    expect(
      strip(
        [
          [255, 255, 255, 0],
          [255, 255, 255, 0],
        ],
        'srgb',
      ),
    ).toEqual([0, 0, 0, 0])
  })

  it('keeps packed values independent and averages transmission before encoding optical depth', () => {
    const format = ['opacity', { opticalDepth: 4 }, 'transmission', 'linear']
    const depth = Math.round((-Math.log((1 + Math.exp(-4)) / 2) * 255) / 4)
    expect(
      strip(
        [
          [255, 255, 0, 255],
          [0, 0, 255, 0],
        ],
        format,
      ),
    ).toEqual([128, depth, 128, 128])
  })

  it('accounts for split texels along non-integer footprints', () => {
    const format = ['linear', 'linear', 'linear']
    expect(
      strip(
        [
          [0, 0, 0, 255],
          [255, 90, 30, 255],
          [255, 0, 0, 255],
        ],
        format,
        2,
      ),
    ).toEqual([85, 30, 10, 255, 255, 30, 10, 255])
  })

  it('rejects ambiguous channels, upsampling and invalid depth scales', () => {
    const pixel = [[0, 0, 0, 255]]
    expect(() => strip(pixel, 'srgb', 2)).toThrow()
    expect(() => strip(pixel, ['linear'])).toThrow()
    expect(() => strip(pixel, ['opacity', { opticalDepth: 0 }, 'linear'])).toThrow()
  })
})
