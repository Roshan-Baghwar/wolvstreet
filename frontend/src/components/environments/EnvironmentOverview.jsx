import { Link } from 'react-router-dom'
import { ENVIRONMENTS } from '../../content/site'
import './EnvironmentOverview.css'

// The ecosystem hangs from the wordmark: each environment's column starts
// where its letter pair starts (--ws-pair-columns, set by the site layout).
export default function EnvironmentOverview({ id = 'environments', title = 'One institution. Five environments.' }) {
  return (
    <section className="ws-section ws-overview" aria-labelledby={`${id}-title`}>
      <div className="ws-section-head" data-reveal>
        <p className="ws-info">The organisation</p>
        <h2 id={`${id}-title`}>{title}</h2>
      </div>
      <ol className="ws-overview-grid">
        {ENVIRONMENTS.map((item, i) => (
          <li key={item.id} data-reveal style={{ '--d': `${i * 70}ms` }}>
            <Link to={item.path} className={`ws-overview-cell${item.internal ? ' ws-on-ink' : ''}`}>
              <span className="ws-pair" aria-hidden="true">{item.pair}</span>
              <h3>{item.name}</h3>
              <span className="ws-info">{item.verb}</span>
              <p>{item.line}</p>
              <span className="ws-info">{item.status}</span>
            </Link>
          </li>
        ))}
      </ol>
    </section>
  )
}
