import { Link } from 'react-router-dom'
import { ENVIRONMENTS } from '../../content/site'
import { STRUCTURE } from '../../content/home'
import './EcosystemSection.css'

const byId = Object.fromEntries(ENVIRONMENTS.map(item => [item.id, item]))

// The organisation hangs from the wordmark: each environment's column starts
// where its letter pair starts (--ws-pair-columns). The four public
// environments share one rule; Desk stands apart on the ink plane.
export default function EcosystemSection() {
  return (
    <section id="structure" className="ws-section ws-home-section ws-structure-section" aria-labelledby="structure-title">
      <div className="ws-home-head" data-reveal>
        <p className="ws-info">{STRUCTURE.label}</p>
        <h2 id="structure-title">{STRUCTURE.title}</h2>
      </div>
      <div className="ws-structure">
        {STRUCTURE.groups.map(group => (
          <div key={group.id} className={`ws-structure-group ws-structure-${group.id}`}>
            <p className="ws-structure-label ws-info" id={`structure-${group.id}`}>{group.label}</p>
            <ol className="ws-structure-list" aria-labelledby={`structure-${group.id}`}>
              {group.ids.map(id => byId[id]).map(item => (
                <li key={item.id} data-reveal style={{ '--d': `${ENVIRONMENTS.indexOf(item) * 70}ms` }}>
                  <div className={`ws-structure-cell${item.internal ? ' ws-on-ink' : ''}`}>
                    <span className="ws-pair" aria-hidden="true">{item.pair}</span>
                    <h3 className="ws-structure-name"><Link to={item.path}>{item.name}</Link></h3>
                    <p className="ws-structure-verb">{item.verb}</p>
                    <p className="ws-structure-line">{item.line}</p>
                    <p className="ws-structure-status ws-info"><span className="ws-visually-hidden">Status: </span>{item.status}</p>
                  </div>
                </li>
              ))}
            </ol>
          </div>
        ))}
      </div>
      <p className="ws-structure-note" data-reveal>{STRUCTURE.note}</p>
    </section>
  )
}
