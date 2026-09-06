import { useId, useState } from 'react'

export default function Accordion({ question, children }) {
  const id = useId()
  const [open, setOpen] = useState(false)
  return (
    <div className={`pub-accordion${open ? ' pub-accordion-open' : ''}`}>
      <h3>
        <button
          id={`${id}-trigger`}
          type="button"
          aria-expanded={open}
          aria-controls={`${id}-panel`}
          onClick={() => setOpen(value => !value)}
        >
          <span>{question}</span>
          <span className="pub-accordion-indicator" aria-hidden="true" />
        </button>
      </h3>
      <div
        id={`${id}-panel`}
        className="pub-accordion-panel"
        role="region"
        aria-labelledby={`${id}-trigger`}
        aria-hidden={!open}
        inert={!open}
      >
        <div className="pub-accordion-content"><p>{children}</p></div>
      </div>
    </div>
  )
}
