import { MathUtils } from 'three'

/** The clock starts on the first positioned frame. No loop while waiting for SPICE. */
export function createOpticalFocus(canvas: HTMLCanvasElement) {
  const demo = new URLSearchParams(location.search).get('demo') === '1'
  const motion = matchMedia('(prefers-reduced-motion: reduce)')
  const duration = demo ? 2520 : 1060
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
      const t = started === undefined ? 0 : (now - started) / duration
      if (t >= 1 || (positioned && motion.matches)) {
        clear()
        return { diameter: 0, finished: true, animate: false }
      }

      // A quick initial pull, followed by one small correction through best focus.
      // The preview's surface maps keep refining after the limb has sharpened.
      const defocus =
        1 -
        MathUtils.smootherstep(t, 0, 0.76) +
        0.095 * MathUtils.smoothstep(t, 0.67, 0.81) * (1 - MathUtils.smoothstep(t, 0.81, 1))
      const scale = MathUtils.clamp(Math.min(canvas.clientWidth, canvas.clientHeight) / 740, 0.62, 1.3)
      const blur = scale * (13 * defocus ** 3 + 4 * defocus)
      // Keep the unpositioned sky below the contrast at which a change of
      // orientation reads as camera movement. Never crossfade two sets of stars.
      const light = 0.065 + 0.935 * MathUtils.smoothstep(t, 0, 0.46)
      canvas.style.filter = `blur(${blur}px)`
      canvas.style.opacity = String(light)
      return { diameter: motion.matches ? 0 : scale * 78 * defocus, finished: false, animate: positioned }
    },
    clear,
  }
}
