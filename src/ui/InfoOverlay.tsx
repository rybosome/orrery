import { useCallback, useEffect, useId, useRef, type ReactNode } from 'react'

/** Props for {@link InfoOverlay}. */
export interface InfoOverlayProps {
  isOpen: boolean
  title: string
  children: ReactNode
  onClose: () => void
}

/**
 * Simple modal used for small, touch-friendly "what does this setting do?" help.
 *
 * - Desktop: typically opened by clicking a small `?` button
 * - Mobile: tap-safe, bottom-sheet-ish via CSS
 */
export function InfoOverlay({ isOpen, title, children, onClose }: InfoOverlayProps) {
  const dialogRef = useRef<HTMLDivElement | null>(null)
  const titleId = useId()

  // Close on Escape without triggering underlying canvas shortcuts
  useEffect(() => {
    if (!isOpen) return

    const handleKeyDown = (e: KeyboardEvent) => {
      if (e.key === 'Escape') {
        e.preventDefault()
        e.stopPropagation()
        onClose()
      }
    }

    document.addEventListener('keydown', handleKeyDown)
    return () => document.removeEventListener('keydown', handleKeyDown)
  }, [isOpen, onClose])

  // Auto-focus close button on open and restore previous focus on close
  useEffect(() => {
    if (!isOpen || !dialogRef.current) return

    const previousFocus = document.activeElement instanceof HTMLElement ? document.activeElement : null
    const closeButton = dialogRef.current.querySelector<HTMLButtonElement>('.infoCloseButton')
    closeButton?.focus()

    return () => {
      if (previousFocus?.isConnected) previousFocus.focus()
    }
  }, [isOpen])

  const handleBackdropClick = useCallback(
    (e: React.MouseEvent) => {
      if (e.target === e.currentTarget) onClose()
    },
    [onClose],
  )

  if (!isOpen) return null

  return (
    <div className="infoBackdrop" onClick={handleBackdropClick} role="presentation">
      <div ref={dialogRef} className="infoDialog" role="dialog" aria-modal="true" aria-labelledby={titleId}>
        <div className="infoHeader">
          <h2 id={titleId} className="infoTitle">
            {title}
          </h2>
          <button className="infoCloseButton" onClick={onClose} type="button" aria-label="Close">
            ×
          </button>
        </div>
        <div className="infoContent">{children}</div>
      </div>
    </div>
  )
}
