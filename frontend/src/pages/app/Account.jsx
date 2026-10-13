import { useEffect } from 'react'
import { SiteTextLink, TextLink } from '../../components/actions/Actions'
import { eventWhen } from '../../components/home/eventFormat'
import { Facts } from '../../components/page/PageIntro'
import { ENVIRONMENTS } from '../../content/site'
import { useDocumentTitle } from '../../hooks/useDocumentTitle'
import { useMyRegistrations } from '../../hooks/useMyRegistrations'
import { isAdmin } from '../../session/roles'
import { useSession } from '../../session/useSession'
import './Auth.css'

const PARTICIPATING = ENVIRONMENTS.filter(item => !item.internal)

// The signed-in home, "Your WOLVSTREET" (Issue #130, dashboard D-1; UX §15,
// FQ-18): the thin account layer, not an aggregated dashboard (FX-05). It
// says who is signed in and where they can go. The four environments are
// peers in a stable order, described without their rollout status (Issue
// #129, decision A) and linked to their public pages; none is a default.
// /auth/me cannot tell a new ID from a returning one, so every ID sees the
// same page; the note under the environments is for someone who verified on
// another device, where no intent is held. Shown only inside RequireSession; the details are the last
// /auth/me answer. The admin console is linked only for the admin role
// (Milestone B-1); role names themselves are never shown. "Change password"
// leads to /account/password (Issue #134, G-1). "Your Academy
// events" (Issue #132, D-2) lists the server's upcoming group only; there is
// no Continue action, and the page never reads the return intent.
export default function Account() {
  useDocumentTitle('Your WOLVSTREET')
  const { user } = useSession()
  return (
    <section className="ws-section ws-auth" aria-labelledby="page-title">
      <div className="ws-auth-head">
        <p className="ws-info">WOLVSTREET ID</p>
        <h1 id="page-title">Your WOLVSTREET</h1>
      </div>
      <p className="ws-auth-line">One WOLVSTREET ID across Academy, Lab, Floor and Mind. Taking part is your choice, environment by environment.</p>
      <section className="ws-auth-part" aria-labelledby="explore-title">
        <h2 id="explore-title">Explore WOLVSTREET</h2>
        <ul className="ws-account-envs">
          {PARTICIPATING.map(item => (
            <li key={item.id}>
              <h3>{item.name}</h3>
              <p className="ws-info">{item.verb}</p>
              <p>{item.line}</p>
              <SiteTextLink to={item.path}>Explore {item.name}</SiteTextLink>
            </li>
          ))}
        </ul>
        <p className="ws-auth-line ws-account-note">If you were registering for an event, open it again: registration is complete only once you confirm it.</p>
      </section>
      <AcademyEvents />
      <section className="ws-auth-part" aria-labelledby="account-title">
        <h2 id="account-title">Account</h2>
        <Facts items={[['Name', user.full_name], ['Email', user.email]]} />
        <div className="ws-auth-aside">
          <TextLink to="/account/password">Change password</TextLink>
          {isAdmin(user) && <TextLink to="/admin">Academy admin</TextLink>}
        </div>
      </section>
    </section>
  )
}

// The labels for the registration statuses the upcoming group can hold.
const REGISTRATION_LABELS = { confirmed: 'Registered', waitlisted: 'On the waitlist' }

// The caller's upcoming Academy registrations, exactly as GET
// /academy/me/registrations groups them: past and cancelled (which includes a
// confirmed registration for a cancelled event) are not shown, and nothing is
// derived from other fields. Read-only: titles lead to the public event page,
// never to the registration destination. A 401 asks the session again, so the
// protected route can respond; until it does, the section offers a retry and
// never claims there are no events.
function AcademyEvents() {
  const { status, registrations, reload } = useMyRegistrations()
  const { refresh } = useSession()
  useEffect(() => { if (status === 'session-ended') refresh() }, [status, refresh])

  let body
  if (status === 'loading') {
    body = <p className="ws-info" aria-busy="true">Loading your Academy events.</p>
  } else if (status !== 'ready') {
    body = (
      <div className="ws-auth-status">
        <p>Your Academy events could not be loaded.</p>
        <button type="button" className="ws-text-link" onClick={reload}><span>Try again</span></button>
      </div>
    )
  } else if (registrations.upcoming.length === 0) {
    body = (
      <>
        <p className="ws-auth-line">You have no upcoming Academy events.</p>
        <SiteTextLink to="/academy">Explore Academy</SiteTextLink>
      </>
    )
  } else {
    body = (
      <ul className="ws-account-events">
        {registrations.upcoming.map(registration => {
          const { event } = registration
          const when = eventWhen(event)
          return (
            <li key={registration.id}>
              <SiteTextLink to={`/academy/events/${event.slug}`} arrow={false}>{event.title}</SiteTextLink>
              <p>{when ? <time dateTime={when.iso}>{when.date}, {when.time}</time> : 'Schedule to be announced'}</p>
              <p className="ws-info">{REGISTRATION_LABELS[registration.status]}</p>
            </li>
          )
        })}
      </ul>
    )
  }
  return (
    <section className="ws-auth-part" aria-labelledby="academy-events-title">
      <h2 id="academy-events-title">Your Academy events</h2>
      {body}
    </section>
  )
}
