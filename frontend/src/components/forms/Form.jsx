// The application host's form parts (docs/frontend/02-c3-frontend-foundation.md,
// "Application host pages"), styled by pages/app/Auth.css: a labelled field
// whose error is in words and linked by aria-describedby, and the form's
// message, which takes focus after a failed submission.

export function Field({ id, label, hint, error, inputRef, ...input }) {
  const described = [hint && `${id}-hint`, error && `${id}-error`].filter(Boolean).join(' ') || undefined
  return (
    <div className="ws-field">
      <label htmlFor={id}>{label}</label>
      {hint && <p className="ws-field-hint" id={`${id}-hint`}>{hint}</p>}
      <input id={id} ref={inputRef} aria-invalid={error ? true : undefined} aria-describedby={described} {...input} />
      {error && <p className="ws-field-error" id={`${id}-error`}>{error}</p>}
    </div>
  )
}

// The same field around a <select>; `options` are [value, label] pairs, and
// `placeholder` adds a first, empty choice.
export function SelectField({ id, label, hint, error, options, placeholder, ...select }) {
  const described = [hint && `${id}-hint`, error && `${id}-error`].filter(Boolean).join(' ') || undefined
  return (
    <div className="ws-field">
      <label htmlFor={id}>{label}</label>
      {hint && <p className="ws-field-hint" id={`${id}-hint`}>{hint}</p>}
      <select id={id} aria-invalid={error ? true : undefined} aria-describedby={described} {...select}>
        {placeholder && <option value="">{placeholder}</option>}
        {options.map(([value, text]) => <option key={value} value={value}>{text}</option>)}
      </select>
      {error && <p className="ws-field-error" id={`${id}-error`}>{error}</p>}
    </div>
  )
}

// The same field around a <textarea>.
export function TextAreaField({ id, label, hint, error, ...textarea }) {
  const described = [hint && `${id}-hint`, error && `${id}-error`].filter(Boolean).join(' ') || undefined
  return (
    <div className="ws-field">
      <label htmlFor={id}>{label}</label>
      {hint && <p className="ws-field-hint" id={`${id}-hint`}>{hint}</p>}
      <textarea id={id} aria-invalid={error ? true : undefined} aria-describedby={described} {...textarea} />
      {error && <p className="ws-field-error" id={`${id}-error`}>{error}</p>}
    </div>
  )
}

// A consent control: an explicit, unticked checkbox with its own label.
export function Consent({ id, children, error, ...input }) {
  return (
    <div className="ws-consent">
      <input id={id} type="checkbox" aria-invalid={error ? true : undefined} {...input} />
      <label htmlFor={id}>{children}</label>
    </div>
  )
}

// The failure of the last submission, focused by the page; `wait` is the
// Retry-After countdown in seconds.
export function FormMessage({ failure, wait = 0, messageRef }) {
  if (!failure) return null
  return (
    <div className="ws-form-error" ref={messageRef} tabIndex={-1}>
      <p><span className="ws-visually-hidden">Error: </span>{failure.message}</p>
      {wait > 0 && <p className="ws-info">Try again in {wait} s</p>}
    </div>
  )
}
