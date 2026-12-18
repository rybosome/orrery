type PackedField = 'linear' | 'opacity' | 'transmission' | { opticalDepth: number }
export type PlanetMip = {
  width: number
  height?: number
  /** Straight sRGB + opacity, or independently encoded R, G, B, A data. */
  format: 'srgb' | [PackedField, PackedField, PackedField, PackedField?]
}
type Image = { width: number; height: number; data: Uint8Array }
export function downsamplePlanetMap(image: Image, settings: PlanetMip): Image
export function mip(source: string, settings?: PlanetMip): Buffer
