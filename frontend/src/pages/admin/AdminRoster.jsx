import { rosterCount, rosterGroups, ROSTER_STATES } from '../../components/admin/adminRoster'

// The event's registrations on its admin page (Milestone B-3): read-only, in
// every event status, with no control on any row. `registrations` is the
// page's own read of them; a read that is loading or failed never shows the
// empty line or a count. Refresh registrations re-reads only this list; the
// page reads it again with the event after any other action. A refused
// session or role replaces the whole console (useAdminRead), so no roster
// detail stays rendered.
export default function EventRoster({ event, registrations }) {
  const { status } = registrations
  const ready = status === 'ready' && Array.isArray(registrations.data)
  return (
    <section className="ws-admin-roster" aria-labelledby="roster-title" aria-busy={status === 'loading' ? true : undefined}>
      <div className="ws-admin-head">
        <h2 id="roster-title">Registrations</h2>
        {ready && <button type="button" className="ws-text-link" onClick={registrations.reload}><span>Refresh registrations</span></button>}
      </div>
      {status === 'loading' && <p className="ws-info">{ROSTER_STATES.loading}</p>}
      {status !== 'loading' && !ready && (
        <div>
          <p className="ws-auth-line">{ROSTER_STATES.error}</p>
          <button type="button" className="ws-text-link" onClick={registrations.reload}><span>Try again</span></button>
        </div>
      )}
      {ready && (registrations.data.length === 0
        ? <p className="ws-auth-line">{ROSTER_STATES.empty}</p>
        : <RosterList event={event} registrations={registrations.data} />)}
    </section>
  )
}

export function RosterList({ event, registrations }) {
  return (
    <>
      <p className="ws-auth-line">{rosterCount(registrations)}</p>
      {rosterGroups(registrations, event).map(group => (
        <div key={group.status} className="ws-admin-roster-group">
          <h3>{group.heading}</h3>
          <ul className="ws-admin-roster-list ws-ledger">
            {group.rows.map(row => (
              <li key={row.key} className="ws-admin-registration">
                <h4>{row.name}</h4>
                <p className="ws-admin-registration-email">{row.email}</p>
                <p>{row.status}</p>
                {row.suspended && <p className="ws-auth-line">{row.suspended}</p>}
                <p className="ws-admin-registration-meta">{row.registered}</p>
                <p className="ws-admin-registration-meta">{row.acknowledgement}</p>
              </li>
            ))}
          </ul>
        </div>
      ))}
    </>
  )
}
