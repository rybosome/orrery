const rampMs = 180
const msPerDoubling = 250

/** Equal ratios take equal time, with short ramps for starting and stopping. */
export function zoomFlight(from: number, to: number) {
  const ratio = to / from
  const duration = Math.max(440, rampMs + Math.abs(Math.log2(ratio)) * msPerDoubling)
  // Integrate a trapezoidal speed curve in log distance. Each ramp covers
  // half the distance that cruising would over the same time.
  function radiusAt(elapsed: number) {
    if (elapsed <= 0) return from
    if (elapsed >= duration) return to
    const remaining = duration - elapsed
    const travel = duration - rampMs
    const progress =
      elapsed < rampMs
        ? elapsed ** 2 / (2 * rampMs)
        : remaining < rampMs
          ? travel - remaining ** 2 / (2 * rampMs)
          : elapsed - rampMs / 2
    return from * ratio ** (progress / travel)
  }
  return { duration, radiusAt }
}
