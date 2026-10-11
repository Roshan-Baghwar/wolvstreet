import { TextLink } from '../../components/actions/Actions'
import { Facts } from '../../components/page/PageIntro'
import { useDocumentTitle } from '../../hooks/useDocumentTitle'
import { isAdmin } from '../../session/roles'
import { useSession } from '../../session/useSession'
import './Auth.css'

// The minimal Layer 1 home (Issue #98 slice A): who is signed in, and that no
// environment is open here yet. The account layer itself is a later design.
// Shown only inside RequireSession; the details are the last /auth/me answer.
// The admin console is linked only for the admin role (Milestone B-1);
// role names themselves are never shown.
export default function Account() {
  useDocumentTitle('Your account')
  const { user } = useSession()
  return (
    <section className="ws-section ws-auth" aria-labelledby="page-title">
      <div className="ws-auth-head">
        <p className="ws-info">WOLVSTREET identity</p>
        <h1 id="page-title">Your account</h1>
      </div>
      <Facts items={[['Name', user.full_name], ['Email', user.email]]} />
      <div className="ws-auth-aside">
        <p>No environment is open to you here yet. To take part in the Academy, choose an event and confirm your registration on its page. If you were registering for an event, open it again: registration is complete only once you confirm it.</p>
        <TextLink to="/academy">Browse Academy events</TextLink>
      </div>
      {isAdmin(user) && <div className="ws-auth-aside"><TextLink to="/admin">Academy admin</TextLink></div>}
    </section>
  )
}
