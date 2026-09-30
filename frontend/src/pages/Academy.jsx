import { TextLink } from '../components/actions/Actions'
import EventList from '../components/academy/EventList'
import PageIntro, { Facts } from '../components/page/PageIntro'
import { DOOR, EVENTS, INTRO, METHOD, ONWARD } from '../content/academy'
import { ENVIRONMENTS } from '../content/site'
import { useDocumentTitle } from '../hooks/useDocumentTitle'
import { useUpcomingEvents } from '../hooks/useUpcomingEvents'
import '../components/home/PrinciplesSection.css' // the numbered ledger
import './Home.css' // the shared section rhythm and split
import './Academy.css'

const ACADEMY = ENVIRONMENTS.find(item => item.id === 'academy')

// The Academy overview (UX specification §14, §14.1): what it is, how it is
// open, its calendar from the public API, its method, and what it is not.
export default function Academy() {
  useDocumentTitle(ACADEMY.name)
  const events = useUpcomingEvents(Infinity)
  return (
    <>
      <PageIntro label={`01 · ${ACADEMY.verb}`} title={ACADEMY.name} status={ACADEMY.status} line={ACADEMY.line}>
        <div className="ws-academy-actions">
          <a className="ws-button" href={INTRO.primary.href}>{INTRO.primary.label}</a>
          <a className="ws-text-link" href={INTRO.secondary.href}><span>{INTRO.secondary.label} <span aria-hidden="true">↓</span></span></a>
        </div>
      </PageIntro>

      <section className="ws-section ws-home-section ws-split" aria-labelledby="academy-door-title">
        <div className="ws-split-head" data-reveal>
          <p className="ws-info">{DOOR.label}</p>
          <h2 id="academy-door-title">{DOOR.title}</h2>
          <p className="ws-home-lead">{DOOR.lead}</p>
          <Facts items={DOOR.facts} />
        </div>
        <div className="ws-split-body" data-reveal style={{ '--d': '90ms' }}>
          <h3 className="ws-academy-subtitle" id="academy-formats-title">{DOOR.formatsTitle}</h3>
          <Ledger items={DOOR.formats} labelledBy="academy-formats-title" />
        </div>
      </section>

      <section id="academy-events" className="ws-section ws-home-section ws-split" aria-labelledby="academy-events-title">
        <div className="ws-split-head" data-reveal>
          <p className="ws-info">{EVENTS.label}</p>
          <h2 id="academy-events-title">{EVENTS.title}</h2>
          <p className="ws-home-lead">{EVENTS.note}</p>
        </div>
        <div className="ws-split-body" data-reveal style={{ '--d': '90ms' }}>
          <EventList {...events} labelledBy="academy-events-title" />
        </div>
      </section>

      <section id="academy-method" className="ws-section ws-home-section ws-split" aria-labelledby="academy-method-title">
        <div className="ws-split-head" data-reveal>
          <p className="ws-info">{METHOD.label}</p>
          <h2 id="academy-method-title">{METHOD.title}</h2>
          <p className="ws-home-lead">{METHOD.lead}</p>
        </div>
        <div className="ws-split-body" data-reveal style={{ '--d': '90ms' }}>
          <h3 className="ws-academy-subtitle" id="academy-pillars-title">{METHOD.pillarsTitle}</h3>
          <Ledger items={METHOD.pillars} labelledBy="academy-pillars-title" />
          <p className="ws-academy-boundary">{METHOD.boundaries}</p>
        </div>
      </section>

      <section className="ws-section ws-home-section ws-split" aria-labelledby="academy-onward-title">
        <div className="ws-split-head" data-reveal>
          <h2 className="ws-info ws-academy-onward-label" id="academy-onward-title">{ONWARD.label}</h2>
        </div>
        <div className="ws-split-body" data-reveal style={{ '--d': '90ms' }}>
          <p className="ws-academy-onward">{ONWARD.line}</p>
          <TextLink to={ONWARD.link.to}>{ONWARD.link.label}</TextLink>
        </div>
      </section>
    </>
  )
}

function Ledger({ items, labelledBy }) {
  return (
    <ol className="ws-principles" aria-labelledby={labelledBy}>
      {items.map(([title, text], i) => (
        <li key={title}>
          <span className="ws-info" aria-hidden="true">{String(i + 1).padStart(2, '0')}</span>
          <h4>{title}</h4>
          <p>{text}</p>
        </li>
      ))}
    </ol>
  )
}
