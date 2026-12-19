
import { useEffect, useState } from 'react'
import { useNavigate, useParams } from 'react-router-dom'
import { ArrowLeft, Activity, Clock, Layers } from 'lucide-react'
import { getSessionById, getSessionResults } from '../services/api'

function SessionDetails() {
  const { sessionId } = useParams()
  const navigate = useNavigate()

  const [session, setSession] = useState(null)
  const [results, setResults] = useState([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')

  useEffect(() => {
    const loadDetails = async () => {
      try {
        setLoading(true)
        setError('')

        const [sessionData, resultsData] = await Promise.all([
          getSessionById(sessionId),
          getSessionResults(sessionId)
        ])

        setSession(sessionData)
        setResults(Array.isArray(resultsData) ? resultsData : [])
      } catch (err) {
        setError(
          err.response?.data?.detail || 'Failed to load session details.'
        )
      } finally {
        setLoading(false)
      }
    }

    loadDetails()
  }, [sessionId])

  if (loading) {
    return <p className="empty-message">Loading session details...</p>
  }

  if (error) {
    return <p className="error-message">{error}</p>
  }

  if (!session) {
    return <p className="empty-message">Session not found.</p>
  }

  return (
    <div className="sessions-page">
      <button className="back-button" onClick={() => navigate('/sessions')}>
        <ArrowLeft size={17} />
        Back to Sessions
      </button>

      <div className="page-heading">
        <div>
          <h1>Session #{session.id}</h1>
          <p>{session.project_name}</p>
        </div>

        <span className={`session-status ${session.status}`}>
          {session.status}
        </span>
      </div>

      <section className="details-grid">
        <article className="dashboard-panel">
          <Layers size={23} />
          <p>Profiler Type</p>
          <h3>{session.profiling_type}</h3>
        </article>

        <article className="dashboard-panel">
          <Activity size={23} />
          <p>Session Status</p>
          <h3>{session.status}</h3>
        </article>

        <article className="dashboard-panel">
          <Clock size={23} />
          <p>Started At</p>
          <h3>
            {session.started_at
              ? new Date(session.started_at).toLocaleString()
              : '—'}
          </h3>
        </article>
      </section>

      <section className="dashboard-panel results-panel">
        <h2 className="panel-title">Profiling Results</h2>

        {results.length === 0 ? (
          <p className="empty-message">
            No profiling results available yet.
            Results will appear after profiling is completed.
          </p>
        ) : (
          <div className="table-container">
            <table className="sessions-table">
              <thead>
                <tr>
                  <th>Result ID</th>
                  <th>Profiler</th>
                  <th>Status</th>
                  <th>Duration (ms)</th>
                  <th>Created At</th>
                </tr>
              </thead>

              <tbody>
                {results.map(result => (
                  <tr key={result.id}>
                    <td>#{result.id}</td>
                    <td>{result.profiler_type}</td>
                    <td>{result.status}</td>
                    <td>{result.duration_ms}</td>
                    <td>
                      {result.created_at
                        ? new Date(result.created_at).toLocaleString()
                        : '—'}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>
    </div>
  )
}

export default SessionDetails
