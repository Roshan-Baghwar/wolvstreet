import { instantLabel } from '../academy/eventDetail'
import { resolveWallTime } from './eventTime'

// A date and time entered as it reads in `zone` (an IANA name, always shown
// beside the field). The input is read only as its string value, never as
// a Date, so the browser's own timezone takes no part. A time the zone skips
// is refused in words; a time it repeats asks which occurrence, with nothing
// chosen until the admin chooses.
//
// `unavailable`: the zone is one this browser does not know, so the time can
// be neither read nor entered here. The stored instant (`stored`, naive UTC)
// is stated in UTC and kept as it is: no blank input stands in for it.
export default function TimeField({ id, label, zone, value, choice, onChange, onChoice, error, hint, disabled = false, name, unavailable = false, stored = null }) {
  if (unavailable) {
    return (
      <div className="ws-field" role="group" aria-labelledby={`${id}-label`}>
        <p className="ws-info" id={`${id}-label`}>{label}</p>
        <p className="ws-admin-stored">{stored ? `Stored as ${instantLabel(stored, 'UTC')}` : 'Not set'}. Kept as it is.</p>
      </div>
    )
  }
  const resolved = disabled ? { kind: 'empty' } : resolveWallTime(value, zone)
  const gap = resolved.kind === 'gap' ? resolved.message : null
  const shown = error ?? gap
  const described = [`${id}-zone`, hint && `${id}-hint`, shown && `${id}-error`].filter(Boolean).join(' ')
  return (
    <div className="ws-field">
      <label htmlFor={id}>{label}</label>
      <p className="ws-field-hint" id={`${id}-zone`}>Time in <span className="ws-admin-zone">{zone}</span></p>
      {hint && <p className="ws-field-hint" id={`${id}-hint`}>{hint}</p>}
      <input
        id={id} name={name} type="datetime-local" step={60} value={value} disabled={disabled}
        aria-invalid={shown ? true : undefined} aria-describedby={described}
        onChange={change => onChange(change.target.value)}
      />
      {resolved.kind === 'overlap' && (
        <fieldset className="ws-time-choice">
          <legend>This time occurs twice in {zone}. Choose which one:</legend>
          {resolved.options.map((option, index) => (
            <div className="ws-consent" key={option.iso}>
              <input
                id={`${id}-choice-${index}`} type="radio" name={`${id}-choice`} value={option.iso}
                checked={choice === option.iso} onChange={() => onChoice(option.iso)}
              />
              <label htmlFor={`${id}-choice-${index}`}>{option.label}</label>
            </div>
          ))}
        </fieldset>
      )}
      {shown && <p className="ws-field-error" id={`${id}-error`}>{shown}</p>}
    </div>
  )
}
