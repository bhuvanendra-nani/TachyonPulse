
import { useEffect, useMemo, useState } from 'react'
import { RefreshCw, Search, Layers } from 'lucide-react'
import { getSessions } from '../services/api'
import { useNavigate } from 'react-router-dom'

function Sessions() {
  const [sessions, setSessions] = useState([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [search, setSearch] = useState('')
  const [statusFilter, setStatusFilter] = useState('all')
  const [typeFilter, setTypeFilter] = useState('all')
  const navigate = useNavigate()

  const loadSessions = async () => {
    setLoading(true)
    setError('')

    try {
      const data = await getSessions()

      if (!Array.isArray(data)) {
        throw new Error('Invalid sessions response from backend.')
      }

      setSessions(data)
    } catch (err) {
      setError(
        err.response?.data?.detail ||
        err.message ||
        'Failed to load sessions.'
      )
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    loadSessions()
  }, [])

  const profilerTypes = useMemo(
    () => [...new Set(sessions.map(session => session.profiling_type))],
    [sessions]
  )

  const filteredSessions = sessions.filter(session => {
    const matchesSearch =
      session.project_name?.toLowerCase().includes(search.toLowerCase()) ||
      String(session.id).includes(search)

    const matchesStatus =
      statusFilter === 'all' || session.status === statusFilter

    const matchesType =
      typeFilter === 'all' || session.profiling_type === typeFilter

    return matchesSearch && matchesStatus && matchesType
  })

  return (
    <div className="sessions-page">
      <header className="page-heading">
        <div>
          <h1>Profiling Sessions</h1>
          <p>View and manage your Python profiling sessions.</p>
        </div>

        <button
          className="primary-button"
          onClick={loadSessions}
          disabled={loading}
        >
          <RefreshCw size={16} />
          {loading ? 'Refreshing...' : 'Refresh'}
        </button>
      </header>

      <section className="sessions-summary">
        <div className="dashboard-panel">
          <Layers size={24} />
          <p>Total Sessions</p>
          <h2>{sessions.length}</h2>
        </div>
      </section>

      <section className="dashboard-panel sessions-list-panel">
        <div className="sessions-toolbar">
          <div className="sessions-search">
            <Search size={17} />
            <input
              value={search}
              onChange={event => setSearch(event.target.value)}
              placeholder="Search project name or session ID..."
            />
          </div>

          <select
            value={statusFilter}
            onChange={event => setStatusFilter(event.target.value)}
          >
            <option value="all">All Statuses</option>
            <option value="pending">Pending</option>
            <option value="running">Running</option>
            <option value="completed">Completed</option>
            <option value="failed">Failed</option>
          </select>

          <select
            value={typeFilter}
            onChange={event => setTypeFilter(event.target.value)}
          >
            <option value="all">All Profiler Types</option>
            {profilerTypes.map(type => (
              <option key={type} value={type}>{type}</option>
            ))}
          </select>
        </div>

        {loading ? (
          <p className="empty-message">Loading sessions...</p>
        ) : error ? (
          <p className="error-message">{error}</p>
        ) : filteredSessions.length === 0 ? (
          <p className="empty-message">No matching sessions found.</p>
        ) : (
          <div className="table-container">
            <table className="sessions-table">
              <thead>
                <tr>
                  <th>Session ID</th>
                  <th>Project Name</th>
                  <th>Profiler Type</th>
                  <th>Status</th>
                  <th>Started At</th>
                  <th>Ended At</th>
                </tr>
              </thead>

              <tbody>
                {filteredSessions.map(session => (
                  <tr
  key={session.id}
  onClick={() => navigate(`/sessions/${session.id}`)}
  style={{ cursor: 'pointer' }}
>
                    <td>#{session.id}</td>
                    <td>{session.project_name}</td>
                    <td>{session.profiling_type}</td>
                    <td>
                      <span className={`session-status ${session.status}`}>
                        {session.status}
                      </span>
                    </td>
                    <td>
                      {session.started_at
                        ? new Date(session.started_at).toLocaleString()
                        : '—'}
                    </td>
                    <td>
                      {session.ended_at
                        ? new Date(session.ended_at).toLocaleString()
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

export default Sessions
