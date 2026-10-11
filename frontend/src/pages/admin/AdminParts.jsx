import { TextLink } from '../../components/actions/Actions'
import { useDocumentTitle } from '../../hooks/useDocumentTitle'
import '../app/Auth.css'

// The console's page parts: the heading block, and the loading, failed and
// not-found states every admin page shares.

export function AdminHead({ label = 'Academy admin', children, headingRef, aside }) {
  return (
    <div className="ws-admin-head">
      <div className="ws-auth-head">
        <p className="ws-info">{label}</p>
        <h1 id="page-title" ref={headingRef} tabIndex={headingRef ? -1 : undefined}>{children}</h1>
      </div>
      {aside}
    </div>
  )
}

// Busy, without live-region chatter.
export function AdminLoading({ what }) {
  return (
    <section className="ws-section ws-admin" aria-busy="true">
      <p className="ws-info">Loading {what}.</p>
    </section>
  )
}

export function AdminLoadFailed({ what, onRetry }) {
  return (
    <section className="ws-section ws-admin" aria-labelledby="page-title">
      <AdminHead>Not available</AdminHead>
      <p className="ws-auth-line">{what} could not be loaded. Nothing has been changed.</p>
      <button type="button" className="ws-text-link" onClick={onRetry}><span>Try again</span></button>
    </section>
  )
}

export function AdminNotFound({ line = 'This admin page does not exist.' }) {
  useDocumentTitle('Not found')
  return (
    <section className="ws-section ws-admin" aria-labelledby="page-title">
      <AdminHead>Not found</AdminHead>
      <p className="ws-auth-line">{line}</p>
      <div className="ws-auth-aside"><TextLink to="/admin/academy/events">Academy events</TextLink></div>
    </section>
  )
}
