import { TextLink } from '../../components/actions/Actions'
import { useDocumentTitle } from '../../hooks/useDocumentTitle'
import '../app/Auth.css'

// A signed-in account without the admin role, or whose role the server has
// stopped accepting: one neutral state, with no detail about what is here.
export default function AdminAccessDenied() {
  useDocumentTitle('Not available')
  return (
    <section className="ws-section ws-auth" aria-labelledby="page-title">
      <div className="ws-auth-head">
        <p className="ws-info">Application</p>
        <h1 id="page-title">Not available</h1>
      </div>
      <p className="ws-auth-line">This area isn’t available to your account.</p>
      <div className="ws-auth-aside"><TextLink to="/account">Your WOLVSTREET</TextLink></div>
    </section>
  )
}
