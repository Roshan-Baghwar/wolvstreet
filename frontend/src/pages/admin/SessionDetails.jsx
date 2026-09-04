import { useEffect, useState } from 'react'
import { AlertCircle, ArrowLeft } from 'lucide-react'
import { Link, useParams } from 'react-router-dom'
import { getAcademySession } from '../../api/academyOperations'
import { getCohort } from '../../api/cohorts'
import SessionWorkspace from '../../components/Operations/SessionWorkspace'
import './Operations.css'

export default function SessionDetails() {
  const { sessionId } = useParams()
  const [data, setData] = useState(null)
  const [isLoading, setIsLoading] = useState(true)
  const [error, setError] = useState('')
  const [notFound, setNotFound] = useState(false)
  useEffect(() => {
    let current = true
    setIsLoading(true); setError(''); setNotFound(false)
    getAcademySession(sessionId).then(async (session) => ({ session, cohort: await getCohort(session.cohort_id) })).then((result) => { if (current) setData(result) }).catch((requestError) => { if (!current) return; if (requestError.status === 404) setNotFound(true); else setError(requestError.message || 'Unable to load this session.') }).finally(() => { if (current) setIsLoading(false) })
    return () => { current = false }
  }, [sessionId])
  if (isLoading) return <div className="operations-state" role="status">Loading session workspace...</div>
  if (notFound) return <div className="operations-state"><AlertCircle size={28} /><h2>Session not found</h2><p>This Academy session may no longer be available.</p><Link className="session-open-link" to="/admin/sessions">Back to Sessions</Link></div>
  if (error || !data) return <div className="operations-state operations-error" role="alert"><AlertCircle size={28} /><h2>Session unavailable</h2><p>{error}</p><Link className="session-open-link" to="/admin/sessions">Back to Sessions</Link></div>
  return <div className="session-workspace-page"><Link className="session-workspace-back" to="/admin/sessions"><ArrowLeft size={16} /> Back to Sessions</Link><SessionWorkspace initialSession={data.session} cohort={data.cohort} /></div>
}
