import { useImperativeHandle, useRef, type Ref } from 'react'
import { MathUtils, Vector3, type PerspectiveCamera } from 'three'

import { formatKm, KM_PER_UNIT, LIGHT_KM_S, lightTime } from '../controls/physicalScale.js'
import { interval } from '../utils/interval.js'

export type ScaleBarHandle = {
  update: (camera: PerspectiveCamera, target: Vector3, height: number) => void
}

/** Measure distances in the plane through the camera target after each rendered frame. */
export function ScaleBar({ ref, enlarged }: { ref: Ref<ScaleBarHandle>; enlarged: boolean }) {
  const barRef = useRef<HTMLDivElement>(null)
  const rulerRef = useRef<HTMLDivElement>(null)
  const captionRef = useRef<HTMLDivElement>(null)

  useImperativeHandle(ref, () => {
    const bar = barRef.current!
    const ruler = rulerRef.current!
    const caption = captionRef.current!
    const focus = new Vector3()
    return {
      update(camera, target, height) {
        const depth = -focus.copy(target).applyMatrix4(camera.matrixWorldInverse).z
        const hidden = depth <= 0 || height === 0
        if (bar.hidden !== hidden) bar.hidden = hidden
        if (hidden) return

        const kmPerPixel = (2 * depth * Math.tan(MathUtils.degToRad(camera.fov / 2)) * KM_PER_UNIT) / height
        const km = interval(140 * kmPerPixel)
        const text = formatKm(km) + ' · ' + lightTime(km / LIGHT_KM_S)
        const width = Number((km / kmPerPixel).toFixed(2)) + 'px'
        if (caption.textContent !== text) caption.textContent = text
        if (ruler.style.width !== width) ruler.style.width = width
      },
    }
  }, [])

  return (
    <div className="distanceScale" ref={barRef} hidden>
      <div className="distanceRuler" ref={rulerRef} />
      <div className="distanceCaption" ref={captionRef} />
      {enlarged && <div className="distanceDetails">Bodies enlarged</div>}
    </div>
  )
}
