import { useId, useState, type ReactNode } from 'react'

/* Small "what does this mean?" affordance. Hover or tap to reveal a plain-English
   explanation of a technical term. Keyboard-focusable. */
export function Info({ children }: { children: ReactNode }) {
  const [open, setOpen] = useState(false)
  return (
    <span className="info" onMouseEnter={() => setOpen(true)} onMouseLeave={() => setOpen(false)}>
      <button
        type="button"
        className="info-dot"
        aria-label="What does this mean?"
        aria-expanded={open}
        onClick={() => setOpen((o) => !o)}
        onBlur={() => setOpen(false)}
        onFocus={() => setOpen(true)}
      >
        ?
      </button>
      <span className={`info-pop ${open ? 'show' : ''}`} role="tooltip">
        {children}
      </span>
    </span>
  )
}

/* Labeled field: plain label, optional hint under the control, optional Info bubble. */
export function Field({
  label,
  hint,
  info,
  wide,
  children,
}: {
  label: string
  hint?: string
  info?: ReactNode
  wide?: boolean
  children: (id: string) => ReactNode
}) {
  const id = useId()
  return (
    <div className={`field ${wide ? 'wide' : ''}`}>
      <label htmlFor={id} className="field-label">
        {label}
        {info && <Info>{info}</Info>}
      </label>
      {children(id)}
      {hint && <span className="field-hint">{hint}</span>}
    </div>
  )
}

type Opt = { value: string; label: string }

/* Segmented control — clearer than a <select> for 2–5 mutually exclusive choices. */
export function Segmented({
  value,
  options,
  onChange,
  ariaLabel,
}: {
  value: string
  options: Opt[]
  onChange: (v: string) => void
  ariaLabel: string
}) {
  return (
    <div className="segmented" role="radiogroup" aria-label={ariaLabel}>
      {options.map((o) => (
        <button
          key={o.value}
          type="button"
          role="radio"
          aria-checked={value === o.value}
          className={`seg ${value === o.value ? 'on' : ''}`}
          onClick={() => onChange(o.value)}
        >
          {o.label}
        </button>
      ))}
    </div>
  )
}

/* A stepper number input with a unit suffix — friendlier than a bare number box. */
export function NumberField({
  id,
  value,
  onChange,
  min,
  max,
  step = 1,
  unit,
}: {
  id: string
  value: number
  onChange: (v: number) => void
  min: number
  max: number
  step?: number
  unit?: string
}) {
  const clamp = (v: number) => Math.min(max, Math.max(min, v))
  return (
    <div className="numfield">
      <input
        id={id}
        type="number"
        value={value}
        min={min}
        max={max}
        step={step}
        onChange={(e) => onChange(Number(e.target.value))}
        className="tnum"
      />
      {unit && <span className="numfield-unit">{unit}</span>}
      <div className="numfield-steppers">
        <button type="button" aria-label="Increase" onClick={() => onChange(clamp(value + step))}>
          ▲
        </button>
        <button type="button" aria-label="Decrease" onClick={() => onChange(clamp(value - step))}>
          ▼
        </button>
      </div>
    </div>
  )
}

/* Progressive-disclosure drawer. Content stays in the DOM (accessible), just hidden. */
export function Disclosure({
  summary,
  sub,
  defaultOpen = false,
  children,
}: {
  summary: string
  sub?: string
  defaultOpen?: boolean
  children: ReactNode
}) {
  const [open, setOpen] = useState(defaultOpen)
  return (
    <div className={`disclosure ${open ? 'open' : ''}`}>
      <button type="button" className="disclosure-head" aria-expanded={open} onClick={() => setOpen((o) => !o)}>
        <span className="disclosure-title">
          <span>{summary}</span>
          {sub && <span className="disclosure-sub">{sub}</span>}
        </span>
        <span className="disclosure-chev" aria-hidden>
          ⌄
        </span>
      </button>
      {open && <div className="disclosure-body">{children}</div>}
    </div>
  )
}
