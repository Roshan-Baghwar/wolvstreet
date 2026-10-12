import { Link } from 'react-router-dom'
import { CURRENT, ENVIRONMENT_ACCESS, INTERNAL, PARTICIPANT, PUBLIC } from '../../content/access'
import { AppTextLink, TextLink } from '../actions/Actions'
import { ledgerRow } from '../ledger/ledger'
import { Facts } from '../page/PageIntro'
import './AccessSections.css'

export function PublicSection() {
  return (
    <section className="ws-section ws-home-section ws-split" aria-labelledby="access-public-title">
      <div className="ws-split-head" data-reveal>
        <p className="ws-info">{PUBLIC.label}</p>
        <h2 id="access-public-title">{PUBLIC.title}</h2>
      </div>
      <div className="ws-split-body" data-reveal style={{ '--d': '90ms' }}>
        <p className="ws-home-lead ws-access-lead">{PUBLIC.lead}</p>
        <ul className="ws-access-open" aria-label="Open to browse">
          {PUBLIC.items.map(([to, label, text]) => (
            <li key={to}>
              <h3><Link to={to}>{label}</Link></h3>
              <p>{text}</p>
            </li>
          ))}
        </ul>
      </div>
    </section>
  )
}

// The participant path is one sequence. Each step states how it is reached
// today; registration happens from an event page (Issue #106 Slice D-b).
export function ParticipantSection() {
  return (
    <section className="ws-section ws-home-section" aria-labelledby="access-participant-title">
      <div className="ws-split">
        <div className="ws-split-head" data-reveal>
          <p className="ws-info">{PARTICIPANT.label}</p>
          <h2 id="access-participant-title">{PARTICIPANT.title}</h2>
        </div>
        <div className="ws-split-body" data-reveal style={{ '--d': '90ms' }}>
          <p className="ws-home-lead ws-access-lead">{PARTICIPANT.lead}</p>
          <p className="ws-access-prose">{PARTICIPANT.identity}</p>
        </div>
      </div>
      <ol className="ws-access-path" aria-label={PARTICIPANT.pathLabel}>
        {PARTICIPANT.steps.map(([name, text, state], i) => (
          <li key={name} className={state === 'Open' ? undefined : 'ws-access-step-closed'} data-reveal style={{ '--d': `${i * 50}ms` }}>
            <span className="ws-info" aria-hidden="true">{String(i + 1).padStart(2, '0')}</span>
            <h3>{name}</h3>
            <p>{text}</p>
            <p className="ws-info ws-access-step-state"><span className="ws-visually-hidden">Status: </span>{state}</p>
          </li>
        ))}
      </ol>
      <div className="ws-access-note" data-reveal>
        <p>{PARTICIPANT.note}</p>
        <div className="ws-access-note-links">
          <AppTextLink to={PARTICIPANT.signIn.to}>{PARTICIPANT.signIn.label}</AppTextLink>
          <AppTextLink to={PARTICIPANT.create.to}>{PARTICIPANT.create.label}</AppTextLink>
        </div>
      </div>
    </section>
  )
}

// The four participation environments are one ledger; Desk is set apart
// beneath it, as everywhere else on the site.
export function EnvironmentAccessSection() {
  const row = ([id, name, model, entry]) => (
    <li key={id} className={ledgerRow(id)}>
      <h3><Link to={`/${id}`}>{name}</Link></h3>
      <p className="ws-access-env-model">{model}</p>
      <p className="ws-access-env-entry ws-info">{entry}</p>
    </li>
  )
  return (
    <section className="ws-section ws-home-section ws-split" aria-labelledby="access-environments-title">
      <div className="ws-split-head" data-reveal>
        <p className="ws-info">{ENVIRONMENT_ACCESS.label}</p>
        <h2 id="access-environments-title">{ENVIRONMENT_ACCESS.title}</h2>
      </div>
      <div className="ws-split-body" data-reveal style={{ '--d': '90ms' }}>
        <p className="ws-home-lead ws-access-lead">{ENVIRONMENT_ACCESS.lead}</p>
        <ul className="ws-access-envs ws-ledger" aria-labelledby="access-environments-title">{ENVIRONMENT_ACCESS.rows.map(row)}</ul>
      </div>
    </section>
  )
}

export function InternalSection() {
  return (
    <section className="ws-section ws-home-section ws-split ws-on-ink" aria-labelledby="access-internal-title">
      <div className="ws-split-head" data-reveal>
        <p className="ws-info">{INTERNAL.label}</p>
        <h2 id="access-internal-title">{INTERNAL.title}</h2>
      </div>
      <div className="ws-split-body" data-reveal style={{ '--d': '90ms' }}>
        {INTERNAL.body.map(text => <p key={text} className="ws-access-ink-body">{text}</p>)}
        <Facts items={INTERNAL.facts} />
        <TextLink to={INTERNAL.link.to}>{INTERNAL.link.label}</TextLink>
      </div>
    </section>
  )
}

export function CurrentSection() {
  return (
    <section className="ws-section ws-home-section ws-split" aria-labelledby="access-current-title">
      <div className="ws-split-head" data-reveal>
        <p className="ws-info">{CURRENT.label}</p>
        <h2 id="access-current-title">{CURRENT.title}</h2>
        <p className="ws-access-principle">{CURRENT.principle}</p>
      </div>
      <div className="ws-split-body" data-reveal style={{ '--d': '90ms' }}>
        {CURRENT.body.map(text => <p key={text} className="ws-access-prose">{text}</p>)}
        <TextLink to={CURRENT.link.to}>{CURRENT.link.label}</TextLink>
      </div>
    </section>
  )
}
