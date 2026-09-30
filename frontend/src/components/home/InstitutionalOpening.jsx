import Wordmark from '../brand/Wordmark'
import { CONTINUATION } from '../../content/site'
import { OPENING } from '../../content/home'

// The C3 opening: the name is the page's foundation and the definition
// continues it from the S. Both actions lead into the page, not away from it.
export default function InstitutionalOpening() {
  return (
    <section className="ws-section ws-band" aria-labelledby="home-title">
      <div className="ws-band-type" data-reveal><Wordmark /></div>
      <h1 className="ws-continuation" id="home-title" data-reveal>
        <span className="ws-visually-hidden">WOLVSTREET </span>{CONTINUATION}
      </h1>
      <div className="ws-band-actions">
        <a className="ws-button" href={OPENING.primary.href}>{OPENING.primary.label}</a>
        <a className="ws-text-link" href={OPENING.secondary.href}><span>{OPENING.secondary.label} <span aria-hidden="true">↓</span></span></a>
      </div>
    </section>
  )
}
