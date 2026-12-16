import { useState } from 'react'
import { normalizeColorHex } from '../normalizeColorHex.js'

/** Keep incomplete edits local while the picker and renderer use the committed color. */
export function HexColorInput({
  label,
  color,
  onCommit,
}: {
  label: string
  color: string
  onCommit: (color: string) => void
}) {
  const [draft, setDraft] = useState<string | null>(null)
  return (
    <input
      className="advancedTextInput"
      type="text"
      aria-label={label}
      value={draft ?? color}
      onChange={(event) => {
        const text = event.target.value
        setDraft(text)
        // Wait for blur before expanding shorthand so a partially typed six-digit color never commits.
        const valid = normalizeColorHex(text)
        if (valid && text.trim().length === 7) onCommit(valid)
      }}
      onBlur={() => {
        const valid = normalizeColorHex(draft)
        if (valid) onCommit(valid)
        setDraft(null)
      }}
      onKeyDown={(event) => {
        if (event.key === 'Enter') event.currentTarget.blur()
      }}
    />
  )
}
