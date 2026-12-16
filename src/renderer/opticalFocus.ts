import { MathUtils } from 'three'

/** The clock starts on the first positioned frame. No loop while waiting for SPICE. */
export function createOpticalFocus(canvas: HTMLCanvasElement) {
  const demo = new URLSearchParams(location.search).get('demo') === '1'
  const motion = matchMedia('(prefers-reduced-motion: reduce)')
  const focusMs = demo ? 1915 : 806
  const fadeMs = demo ? 1160 : 488
  let positioned = false
  let started: number | undefined

  const clear = () => {
    canvas.style.removeProperty('filter')
    canvas.style.removeProperty('opacity')
  }

  return {
    begin() {
      positioned = true
    },
    sample() {
      // GPU setup on the first positioned render can take several frames.
      const now = performance.now()
      if (positioned) started ??= now
      const elapsed = started === undefined ? 0 : now - started
      if (elapsed >= focusMs || (positioned && motion.matches)) {
        clear()
        return { finished: true, animate: false }
      }

      const defocus = 1 - MathUtils.smootherstep(elapsed, 0, focusMs)
      const scale = MathUtils.clamp(Math.min(canvas.clientWidth, canvas.clientHeight) / 740, 0.62, 1.3)
      const blur = scale * (13 * defocus ** 3 + 4 * defocus)
      // Keep the unpositioned sky below the contrast at which a change of
      // orientation reads as camera movement. Never crossfade two sets of stars.
      const light = 0.065 + 0.935 * MathUtils.smoothstep(elapsed, 0, fadeMs)
      canvas.style.filter = `blur(${blur}px)`
      canvas.style.opacity = String(light)
      return { finished: false, animate: positioned }
    },
    clear,
  }
}
