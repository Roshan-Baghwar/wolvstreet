import { PRINCIPLES as COPY } from '../../content/home'
import './PrinciplesSection.css'

// Organisational principles, set as a numbered ledger from the S line.
export default function PrinciplesSection() {
  return (
    <section className="ws-section ws-home-section ws-split" aria-labelledby="principles-title">
      <div className="ws-split-head" data-reveal>
        <p className="ws-info">{COPY.label}</p>
        <h2 id="principles-title">{COPY.title}</h2>
        <p className="ws-home-lead">{COPY.lead}</p>
      </div>
      <ol className="ws-split-body ws-principles" data-reveal style={{ '--d': '90ms' }}>
        {COPY.items.map(([title, text], i) => (
          <li key={title}>
            <span className="ws-info" aria-hidden="true">{String(i + 1).padStart(2, '0')}</span>
            <h3>{title}</h3>
            <p>{text}</p>
          </li>
        ))}
      </ol>
    </section>
  )
}
