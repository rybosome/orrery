const COLOR_HEX_RE = /^#(?:[\da-fA-F]{3}|[\da-fA-F]{6})$/

/** Expand #RGB or #RRGGBB to lowercase six-digit hex, rejecting other CSS colors. */
export function normalizeColorHex(value: unknown): string | null {
  if (typeof value !== 'string') return null

  const trimmed = value.trim()
  if (!COLOR_HEX_RE.test(trimmed)) return null

  if (trimmed.length === 4) {
    return `#${trimmed[1]}${trimmed[1]}${trimmed[2]}${trimmed[2]}${trimmed[3]}${trimmed[3]}`.toLowerCase()
  }

  return trimmed.toLowerCase()
}
