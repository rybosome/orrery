export const DEFAULT_RESUME_RATE_HOUR_SEC_PER_SEC = 60 * 60
export const DEFAULT_RESUME_RATE_DAY_SEC_PER_SEC = 24 * 60 * 60
export const DEFAULT_RESUME_RATE_WEEK_SEC_PER_SEC = 7 * DEFAULT_RESUME_RATE_DAY_SEC_PER_SEC

/** Use the scene's close-up rate for the first third of the physical zoom range. */
export function computeDefaultResumeRateSecPerSecForZoomSlider(
  zoomSlider: number,
  rates: { closeSecPerSec: number; wideSecPerSec: number },
): number {
  return zoomSlider < 100 / 3 ? rates.closeSecPerSec : rates.wideSecPerSec
}
