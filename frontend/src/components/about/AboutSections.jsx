import { Link } from 'react-router-dom'
import { ENVIRONMENTS } from '../../content/site'
import { CAPABILITY, CURRENT, OPERATES, STATEMENT_SECTION, STRUCTURE } from '../../content/about'
import { TextLink } from '../actions/Actions'
import './AboutSections.css'

const byId = Object.fromEntries(ENVIRONMENTS.map(item => [item.id, item]))

export function StatementSection() {
  return (
    <section className="ws-section ws-home-section ws-split" aria-labelledby="statement-title">
      <div className="ws-split-head" data-reveal>
        <p className="ws-info">{STATEMENT_SECTION.label}</p>
        <h2 id="statement-title">{STATEMENT_SECTION.title}</h2>
      </div>
      <div className="ws-split-body ws-about-prose" data-reveal style={{ '--d': '90ms' }}>
        {STATEMENT_SECTION.body.map(text => <p key={text}>{text}</p>)}
      </div>
    </section>
  )
}

function Group({ group }) {
  const internal = group.id === 'organisation'
  return (
    <div className={`ws-about-group ws-about-${group.id}${internal ? ' ws-on-ink' : ''}`}>
      <div className="ws-about-group-head">
        <p className="ws-info" id={`about-${group.id}`}>{group.label}</p>
        <p className="ws-about-group-lead">{group.lead}</p>
      </div>
      <ol className="ws-about-envs" aria-labelledby={`about-${group.id}`}>
        {group.ids.map(id => byId[id]).map(item => (
          <li key={item.id} data-reveal className={!internal && item.id === 'mind' ? 'ws-about-envs-end' : undefined}>
            <span className="ws-pair" aria-hidden="true">{item.pair}</span>
            <h3><Link to={item.path}>{item.name}</Link></h3>
            <p className="ws-about-verb">{item.verb}</p>
            <p className="ws-about-env-line">{item.line}</p>
          </li>
        ))}
      </ol>
    </div>
  )
}

// Participation (four public environments) and Organisation (Desk, on the ink
// plane, apart) are two separate groups, never one list of five.
export function StructureSection() {
  return (
    <section id="structure" className="ws-section ws-home-section" aria-labelledby="about-structure-title">
      <div className="ws-home-head" data-reveal>
        <p className="ws-info">{STRUCTURE.label}</p>
        <h2 id="about-structure-title">{STRUCTURE.title}</h2>
      </div>
      <Group group={STRUCTURE.participation} />
      <Group group={STRUCTURE.organisation} />
      <p className="ws-structure-note" data-reveal>{STRUCTURE.note}</p>
    </section>
  )
}

export function CapabilitySection() {
  return (
    <section className="ws-section ws-home-section" aria-labelledby="capability-title">
      <div className="ws-split">
        <div className="ws-split-head" data-reveal>
          <p className="ws-info">{CAPABILITY.label}</p>
          <h2 id="capability-title">{CAPABILITY.title}</h2>
        </div>
        <p className="ws-home-lead ws-about-lead" data-reveal style={{ '--d': '90ms' }}>{CAPABILITY.lead}</p>
      </div>
      <ol className="ws-about-steps" aria-label="Capability model">
        {CAPABILITY.steps.map(([name, text], i) => (
          <li key={name} data-reveal style={{ '--d': `${i * 50}ms` }}>
            <span className="ws-info" aria-hidden="true">{String(i + 1).padStart(2, '0')}</span>
            <h3>{name}</h3>
            <p>{text}</p>
          </li>
        ))}
      </ol>
      <div className="ws-split ws-about-principles">
        <p className="ws-info ws-split-head">{CAPABILITY.principlesLabel}</p>
        <ul className="ws-principles ws-about-principle-list">
          {CAPABILITY.principles.map(([title, text]) => (
            <li key={title} data-reveal>
              <h3>{title}</h3>
              <p>{text}</p>
            </li>
          ))}
        </ul>
      </div>
    </section>
  )
}

export function OperatesSection() {
  return (
    <section className="ws-section ws-home-section ws-split" aria-labelledby="operates-title">
      <div className="ws-split-head" data-reveal>
        <p className="ws-info">{OPERATES.label}</p>
        <h2 id="operates-title">{OPERATES.title}</h2>
        <p className="ws-about-principle">{OPERATES.principle}</p>
      </div>
      <dl className="ws-split-body ws-about-operates" data-reveal style={{ '--d': '90ms' }}>
        {OPERATES.items.map(([term, text]) => (
          <div key={term}><dt><h3>{term}</h3></dt><dd>{text}</dd></div>
        ))}
      </dl>
    </section>
  )
}

export function CurrentStateSection() {
  return (
    <section className="ws-section ws-home-section ws-split" aria-labelledby="current-title">
      <div className="ws-split-head" data-reveal>
        <p className="ws-info">{CURRENT.label}</p>
        <h2 id="current-title">{CURRENT.title}</h2>
      </div>
      <div className="ws-split-body" data-reveal style={{ '--d': '90ms' }}>
        <p className="ws-home-lead ws-about-lead">{CURRENT.lead}</p>
        <dl className="ws-facts ws-about-state">
          {CURRENT.rows.map(([id, name, status]) => (
            <div key={id} className={id === 'desk' ? 'ws-about-state-desk' : undefined}><dt className="ws-info">{name}</dt><dd>{status}</dd></div>
          ))}
        </dl>
        <TextLink to={CURRENT.link.to}>{CURRENT.link.label}</TextLink>
      </div>
    </section>
  )
}
