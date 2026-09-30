import { TextLink } from '../actions/Actions'
import { Facts } from '../page/PageIntro'
import { DESK as COPY } from '../../content/home'
import './DeskSection.css'

// Desk is the organisation, not a product: the ink plane, no product action,
// and only what the repository establishes. No figures, results or capital.
export default function DeskSection() {
  return (
    <section className="ws-section ws-home-section ws-split ws-desk ws-on-ink" aria-labelledby="desk-title">
      <div className="ws-split-head" data-reveal>
        <p className="ws-info">{COPY.label}</p>
        <h2 id="desk-title">{COPY.title}</h2>
        <p className="ws-desk-principle">{COPY.principle}</p>
      </div>
      <div className="ws-split-body" data-reveal style={{ '--d': '90ms' }}>
        {COPY.body.map(text => <p key={text} className="ws-desk-body">{text}</p>)}
        <Facts items={COPY.facts} />
        <div className="ws-desk-links">
          {COPY.links.map(link => <TextLink key={link.to} to={link.to}>{link.label}</TextLink>)}
        </div>
      </div>
    </section>
  )
}
