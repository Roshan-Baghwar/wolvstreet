import { NavLink, Outlet } from 'react-router-dom'
import { ACCESS_SCREEN } from '../content/access'
import { ENVIRONMENTS } from '../content/site'
import { CREATE_ID_PATH, SIGN_IN_PATH } from './accessPaths'
import './AccessLayout.css'

const PARTICIPATING = ENVIRONMENTS.filter(item => !item.internal)

// The Access screen (Issue #106; UX §12, DD-20, DD-21 as revised): sign-in and
// WOLVSTREET ID creation share one threshold on the ink plane, which AppLayout
// sets for these routes. The threshold states what an ID is and where it
// works, with each environment's public status; the panel switches between
// the two routes and shows the page itself. It adds no behaviour: the pages
// keep their own forms, contracts and states.
export default function AccessLayout() {
  return (
    <div className="ws-entry">
      <div className="ws-entry-statement">
        <p className="ws-entry-word" aria-hidden="true">WOLV<br />STREET</p>
        <p className="ws-entry-line">{ACCESS_SCREEN.statement}</p>
      </div>
      <div className="ws-entry-panel">
        <nav className="ws-entry-switch" aria-label={ACCESS_SCREEN.label}>
          <NavLink to={SIGN_IN_PATH} end>Sign in</NavLink>
          <NavLink to={CREATE_ID_PATH} end>Create WOLVSTREET ID</NavLink>
        </nav>
        <Outlet />
      </div>
      <section className="ws-entry-ledger" aria-labelledby="entry-ledger-title">
        <h2 className="ws-info" id="entry-ledger-title">{ACCESS_SCREEN.ledgerLabel}</h2>
        <ul>
          {PARTICIPATING.map(item => (
            <li key={item.id}>
              <span className="ws-entry-env">{item.name}</span>
              <span className="ws-entry-env-line">{item.line}</span>
              <span className={`ws-info ws-entry-env-status${item.status === 'Open' ? ' ws-entry-env-open' : ''}`}><span className="ws-visually-hidden">Status: </span>{ACCESS_SCREEN.status[item.id] ?? item.status}</span>
            </li>
          ))}
        </ul>
        <p className="ws-entry-note">{ACCESS_SCREEN.note}</p>
      </section>
    </div>
  )
}
