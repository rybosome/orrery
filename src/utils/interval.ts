/** A round 1, 2 or 5 times a power of ten that fits the available space. */
export function interval(limit: number) {
  const unit = 10 ** Math.floor(Math.log10(limit))
  return (limit >= unit * 5 ? 5 : limit >= unit * 2 ? 2 : 1) * unit
}
