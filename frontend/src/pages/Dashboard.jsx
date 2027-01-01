import {
  Activity,
  Layers,
  CheckCircle,
  PlayCircle,
  AlertCircle,
  Bell,
  Zap
} from 'lucide-react'

import { useEffect, useState } from 'react'

import {
  getHealth,
  getSessions,
  createSession,
  getResults,
  startSession,
  stopSession,
  uploadPythonScript
} from '../services/api'

import {
  ResponsiveContainer,
  BarChart,
  Bar,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip
} from 'recharts'
function Dashboard() {
  const [backendStatus, setBackendStatus] = useState('Checking...')
  const [backendConnected, setBackendConnected] = useState(false)

  const [sessions, setSessions] = useState([])
  const [sessionsLoading, setSessionsLoading] = useState(true)

  const [projectName, setProjectName] = useState('')
  const [selectedFile, setSelectedFile] = useState(null)
  const [profilerType, setProfilerType] = useState('function')
  const [creating, setCreating] = useState(false)
  const [processingSessionId, setProcessingSessionId] = useState(null)
  const [message, setMessage] = useState('')
  const [error, setError] = useState('')

  const [results, setResults] = useState([])
  const [resultsLoading, setResultsLoading] = useState(true)
  
  const loadResults = async () => {
  try {
    const data = await getResults()

    if (Array.isArray(data)) {
      setResults(data)
    } else {
      setResults([])
      console.error('Invalid results response:', data)
    }
  } catch (err) {
    console.error('Failed to fetch profiling results:', err)
    setResults([])
  } finally {
    setResultsLoading(false)
  }
}
  const loadSessions = async () => {
    try {
      const data = await getSessions()
      console.log('Sessions API response:', data)

if (Array.isArray(data)) {
  setSessions(data)
} else {
  console.error('Expected sessions array, received:', data)
  setSessions([])
}
    } catch (err) {
      console.error('Failed to fetch sessions:', err)
    } finally {
      setSessionsLoading(false)
    }
  }

  useEffect(() => {
    const checkBackend = async () => {
      try {
        const data = await getHealth()
        setBackendStatus(data.status)
        setBackendConnected(true)
      } catch (err) {
        setBackendStatus('Disconnected')
        setBackendConnected(false)
      }
    }

    checkBackend()
    loadSessions()
    loadResults()
  }, [])

  const handleFileSelect = (event) => {
  const file = event.target.files?.[0]

  if (!file) return

  if (!file.name.toLowerCase().endsWith('.py')) {
    setError('Please select a Python (.py) file.')
    setSelectedFile(null)
    event.target.value = ''
    return
  }

  setSelectedFile(file)
  setError('')
  setMessage('')
}

  const handleCreateSession = async (event) => {
    event.preventDefault()

    if (!projectName.trim()) {
      setError('Please enter a project name.')
      return
    }
   if (profilerType === 'function' && !selectedFile) {
  setError('Please select a Python script.')
  return
}

    setCreating(true)
    setMessage('')
    setError('')

    try {
      let uploadedScript = null

if (profilerType === 'function' && selectedFile) {
  uploadedScript = await uploadPythonScript(selectedFile)
}
      const newSession = await createSession({
        project_name: projectName.trim(),
        profiling_type: profilerType,
        project_path: uploadedScript?.project_path || null
      })

      setMessage(`Session #${newSession.id} created successfully!`)
      setProjectName('')
      await loadSessions()
    } catch (err) {
      setError(
        err.response?.data?.detail || 'Failed to create session.'
      )
    } finally {
      setCreating(false)
    }
  }
  const handleStartSession = async (sessionId) => {
  setProcessingSessionId(sessionId)
  setMessage('')
  setError('')

  try {
    await startSession(sessionId)
    setMessage(`Session #${sessionId} started successfully!`)
    await loadSessions()
  } catch (err) {
    setError(
      err.response?.data?.detail || `Failed to start session #${sessionId}.`
    )
  } finally {
    setProcessingSessionId(null)
  }
}

const handleStopSession = async (sessionId) => {
  setProcessingSessionId(sessionId)
  setMessage('')
  setError('')

  try {
    await stopSession(sessionId)
    setMessage(`Session #${sessionId} stopped successfully!`)
    await Promise.all([loadSessions(), loadResults()])
  } catch (err) {
    setError(
      err.response?.data?.detail || `Failed to stop session #${sessionId}.`
    )
  } finally {
    setProcessingSessionId(null)
  }
}
  const metrics = [
    {
      title: 'Total Sessions',
      value: sessionsLoading ? '...' : sessions.length,
      icon: Layers,
      color: '#8b5cf6'
    },
    {
      title: 'Completed',
      value: sessionsLoading ? '...' : sessions.filter(s => s.status === 'completed').length,
      icon: CheckCircle,
      color: '#10b981'
    },
    {
      title: 'Running',
      value: sessionsLoading ? '...' : sessions.filter(s => s.status === 'running').length,
      icon: PlayCircle,
      color: '#3b82f6'
    },
    {
      title: 'Failed',
      value: sessionsLoading ? '...' : sessions.filter(s => s.status === 'failed').length,
      icon: AlertCircle,
      color: '#f43f5e'
    }
  ]
  const averageDuration = results.length
  ? results.reduce((sum, result) => sum + Number(result.duration_ms || 0), 0) / results.length
  : 0

const averageMemory = results.filter(
  result => result.metrics?.memory_mb != null
)

const memoryAverage = averageMemory.length
  ? averageMemory.reduce(
      (sum, result) => sum + Number(result.metrics.memory_mb), 0
    ) / averageMemory.length
  : 0

const chartData = results.map(result => ({
  name: `#${result.id}`,
  duration: Number(result.duration_ms || 0)
}))


return (
  <>
    <header className="topbar">
      <input className="search-box" placeholder="Search sessions..." />

      <div className="backend-status">
        <span>
          <span className={`status-dot ${backendConnected ? 'connected' : 'disconnected'}`} />
          Backend: {backendStatus}
        </span>
        <Bell size={19} />
      </div>
    </header>

    <section className="welcome-section">
      <div>
        <h1>
          Welcome to <span className="gradient-text">TachyonPulse</span>
        </h1>
        <p>
          Monitor, analyze and optimize your Python application performance.
        </p>
      </div>

      <div className="monitoring-badge">
        <Activity size={16} /> Performance Monitoring
      </div>
    </section>

    <section className="stats-grid">
      {metrics.map((metric) => {
        const Icon = metric.icon

        return (
          <article className="metric-card" key={metric.title}>
            <Icon size={24} color={metric.color} />
            <h3>{metric.title}</h3>
            <strong>{metric.value}</strong>
          </article>
        )
      })}
    </section>

    <section className="stats-grid results-stats">
      <article className="metric-card">
        <Activity size={24} color="#8b5cf6" />
        <h3>Profiling Runs</h3>
        <strong>{resultsLoading ? '...' : results.length}</strong>
      </article>

      <article className="metric-card">
        <Zap size={24} color="#3b82f6" />
        <h3>Average Duration</h3>
        <strong>
          {resultsLoading || !results.length
            ? 'Ã¢â‚¬â€'
            : `${averageDuration.toFixed(2)} ms`}
        </strong>
      </article>

      <article className="metric-card">
        <Layers size={24} color="#10b981" />
        <h3>Average Memory</h3>
        <strong>
          {resultsLoading || !averageMemory.length
            ? 'Ã¢â‚¬â€'
            : `${memoryAverage.toFixed(2)} MB`}
        </strong>
      </article>
    </section>

    <section className="dashboard-grid">
      <article className="dashboard-panel">
        <h2 className="panel-title">Performance Overview</h2>

        {resultsLoading ? (
          <p className="empty-message">Loading performance data...</p>
        ) : results.length === 0 ? (
          <p className="empty-message">
            No profiling results available yet.
          </p>
        ) : (
          <div style={{ width: '100%', height: 300, minWidth: 0 }}>
            <ResponsiveContainer width="100%" height="100%">
              <BarChart
                data={chartData}
                margin={{ top: 20, right: 20, left: 10, bottom: 10 }}
              >
                <CartesianGrid strokeDasharray="3 3" stroke="#334155" />

                <XAxis
                  dataKey="name"
                  stroke="#94a3b8"
                  tick={{ fill: '#94a3b8' }}
                />

                <YAxis
                  stroke="#94a3b8"
                  tick={{ fill: '#94a3b8' }}
                  width={60}
                />

                <Tooltip
                  contentStyle={{
                    backgroundColor: '#172033',
                    border: '1px solid #334155',
                    borderRadius: '8px',
                    color: '#ffffff'
                  }}
                  formatter={(value) => [`${value} ms`, 'Duration']}
                />

                <Bar
                  dataKey="duration"
                  name="Duration"
                  fill="#8b5cf6"
                  radius={[6, 6, 0, 0]}
                />
              </BarChart>
            </ResponsiveContainer>
          </div>
        )}
      </article>

      <article className="dashboard-panel">
        <h2 className="panel-title">Start Profiling</h2>

        <form onSubmit={handleCreateSession}>
          <label>Project Name</label>
          <input
            className="search-box"
            style={{ width: '100%', marginBottom: 15 }}
            placeholder="Enter Python project name"
            value={projectName}
            onChange={(event) => setProjectName(event.target.value)}
          />

          {profilerType === 'function' && (
  <>
    <label>Python Script</label>

    <input
      type="file"
      accept=".py"
      className="search-box"
      style={{ width: '100%', marginBottom: 15 }}
      onChange={handleFileSelect}
    />

    {selectedFile && (
      <small>
        Selected file: {selectedFile.name}
      </small>
    )}
  </>
)}

          <label>Profiler Type</label>
          <select
            className="search-box"
            style={{ width: '100%', margin: '10px 0 20px' }}
            value={profilerType}
            onChange={(event) => setProfilerType(event.target.value)}
          >
            <option value="function">Function Profiler</option>
            <option value="async">Async Profiler</option>
            <option value="thread_resource">Thread Resource Profiler</option>
          </select>

          <button
            className="primary-button"
            type="submit"
            disabled={creating}
          >
            <Zap size={17} />
            {creating ? 'Creating...' : 'Create Session'}
          </button>
        </form>

        {message && <p style={{ color: '#10b981' }}>{message}</p>}
        {error && <p style={{ color: '#f43f5e' }}>{error}</p>}
      </article>
    </section>

    <section className="dashboard-panel recent-sessions">
      <div className="sessions-header">
        <h2 className="panel-title">Recent Sessions</h2>
        <span>{sessions.length} Total Sessions</span>
      </div>

      {sessionsLoading ? (
        <p className="empty-message">Loading sessions...</p>
      ) : sessions.length === 0 ? (
        <p className="empty-message">No profiling sessions created yet.</p>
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
                <th>Actions</th>
              </tr>
            </thead>

            <tbody>
              {sessions.map((session) => (
                <tr key={session.id}>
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
                      : 'Ã¢â‚¬â€'}
                  </td>
                  <td>
  {session.status === 'pending' && (
    <button
      className="primary-button"
      type="button"
      disabled={processingSessionId === session.id}
      onClick={() => handleStartSession(session.id)}
    >
      {processingSessionId === session.id ? 'Starting...' : 'Start'}
    </button>
  )}

  {session.status === 'running' && (
    <button
      className="primary-button"
      type="button"
      disabled={processingSessionId === session.id}
      onClick={() => handleStopSession(session.id)}
    >
      {processingSessionId === session.id ? 'Stopping...' : 'Stop'}
    </button>
  )}

  {['completed', 'failed'].includes(session.status) && 'Ã¢â‚¬â€'}
</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </section>
  </>
)

}

export default Dashboard