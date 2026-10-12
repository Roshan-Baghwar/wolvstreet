import { SiteTextLink, TextLink } from '../../components/actions/Actions'
import { Facts } from '../../components/page/PageIntro'
import { ENVIRONMENTS } from '../../content/site'
import { useDocumentTitle } from '../../hooks/useDocumentTitle'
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
// (Milestone B-1); role names themselves are never shown.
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
      <section className="ws-auth-part" aria-labelledby="account-title">
        <h2 id="account-title">Account</h2>
        <Facts items={[['Name', user.full_name], ['Email', user.email]]} />
        {isAdmin(user) && <TextLink to="/admin">Academy admin</TextLink>}
      </section>
    </section>
  )
}
