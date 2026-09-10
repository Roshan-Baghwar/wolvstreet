import { useEffect, useState } from 'react'
import { getLegacyRewards } from '../../api/evaluations'
import FinanceNav from '../../components/Finance/FinanceNav'
import { dateTime, label, money } from './evaluationFormat'
import './Finance.css'

export default function FinanceRewards() {
  const [data, setData] = useState(null), [error, setError] = useState('')
  useEffect(() => { const controller = new AbortController(); getLegacyRewards({ limit: 100 }, controller.signal).then(setData).catch(e => { if (e.name !== 'AbortError') setError(e.message) }); return () => controller.abort() }, [])
  return <div className="finance-page"><header className="finance-page-header"><div><span className="page-kicker">LEGACY ARCHIVE</span><h2>Historical rewards</h2><p>Retired, read-only reward records. No disbursement action is available.</p></div></header><FinanceNav />
    {error ? <p role="alert">{error}</p> : !data ? <p role="status">Loading historical rewards…</p> : !data.items.length ? <div className="finance-state"><h3>No historical rewards</h3></div> : <div className="finance-table-wrap"><table className="finance-table"><thead><tr><th>Student</th><th>Cycle</th><th>Student amount</th><th>Retained amount</th><th>Historical status</th><th>Received</th><th>Disbursed</th></tr></thead><tbody>{data.items.map(row => <tr key={row.id}><td>{row.student_name}</td><td>{row.cycle_number}</td><td>{money(row.amount_to_student)}</td><td>{money(row.amount_retained_by_wolvstreet)}</td><td>{label(row.historical_status)}</td><td>{dateTime(row.received_at)}</td><td>{dateTime(row.paid_to_student_at)}</td></tr>)}</tbody></table></div>}
  </div>
}
