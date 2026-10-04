import './PageIntro.css'

// The C3 environment plane: a label, the name set wide, its state, then the
// line and supporting detail. Every page opens with it until page designs exist.
export default function PageIntro({ label, title, status, line, onInk = false, children }) {
  return (
    <section className={`ws-section ws-intro${onInk ? ' ws-on-ink' : ''}`} aria-labelledby="page-title">
      <div className="ws-intro-inner" data-reveal>
        <div className="ws-intro-head">
          {label && <p className="ws-info">{label}</p>}
          <h1 id="page-title">{title}</h1>
          {status && <p className="ws-info">{status}</p>}
        </div>
        <div className="ws-intro-body">
          {line && <p className="ws-intro-line">{line}</p>}
          {children}
        </div>
      </div>
    </section>
  )
}

export function Facts({ items }) {
  return (
    <dl className="ws-facts ws-ledger">
      {items.map(([term, value]) => <div key={term}><dt className="ws-info">{term}</dt><dd>{value}</dd></div>)}
    </dl>
  )
}
