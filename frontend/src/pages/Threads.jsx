import { useEffect, useMemo, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import {
  Activity,
  Cpu,
  Database,
  Layers,
  RefreshCw,
  Server,
  Clock3,
} from 'lucide-react'
import { getResults } from '../services/api'

const formatPercent = (value) =>
  typeof value === 'number' && Number.isFinite(value)
    ? `${value.toFixed(2)}%`
    : 'â€”'

const formatBytes = (value) => {
  if (typeof value !== 'number' || !Number.isFinite(value)) return 'â€”'

  if (value < 1024) return `${value} B`

  const units = ['KB', 'MB', 'GB', 'TB']
  let size = value / 1024
  let unitIndex = 0

  while (size >= 1024 && unitIndex < units.length - 1) {
    size /= 1024
    unitIndex += 1
  }

  return `${size.toFixed(2)} ${units[unitIndex]}`
}

const formatDate = (value) => {
  if (!value) return 'â€”'

  const date = new Date(value)

  return Number.isNaN(date.getTime())
    ? 'â€”'
    : date.toLocaleString()
}

export default function Threads() {
  const navigate = useNavigate()

  const [results, setResults] = useState([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')

  const loadResults = async () => {
    try {
      setLoading(true)
      setError('')

      const response = await getResults()
      const records = Array.isArray(response)
        ? response
        : response?.results ?? []

      setResults(records)
    } catch (err) {
      setError(
        err.response?.data?.detail ||
        'Unable to load thread profiling results.'
      )
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    loadResults()
  }, [])

  const threadSessions = useMemo(
    () =>
      results
        .filter(
          (result) =>
            result.profiler_type === 'thread_resource' &&
            result.status === 'completed'
        )
        .sort((a, b) => b.id - a.id),
    [results]
  )

  const latestSession = threadSessions[0] ?? null
  const metrics = latestSession?.metrics ?? {}
  const cpu = metrics.cpu ?? {}
  const memory = metrics.memory ?? {}
  const threadData = metrics.threads ?? {}
  const threads = Array.isArray(threadData.threads)
    ? threadData.threads
    : []

  const threadSummary = useMemo(
    () =>
      threadSessions.reduce(
        (summary, result) => {
          const sessionThreads = result.metrics?.threads ?? {}

          summary.total += Number(sessionThreads.total_threads ?? 0)
          summary.active += Number(sessionThreads.active_thread_count ?? 0)

          return summary
        },
        { total: 0, active: 0 }
      ),
    [threadSessions]
  )

  return (
    <div className="dashboard-page">
      <div className="page-heading">
        <div>
          <h1>Thread Resource Profiler</h1>
          <p>
            Monitor application CPU usage, memory consumption and thread activity.
          </p>
        </div>

        <button
          className="primary-button"
          onClick={loadResults}
          disabled={loading}
        >
          <RefreshCw size={16} />
          {loading ? 'Loading...' : 'Refresh'}
        </button>
      </div>

      {error && (
        <div className="error-message">
          {error}
        </div>
      )}

      {loading && threadSessions.length === 0 ? (
        <section className="dashboard-panel">
          <p>Loading thread profiling data...</p>
        </section>
      ) : !latestSession ? (
        <section className="dashboard-panel" style={{ textAlign: 'center', padding: 40 }}>
          <Layers size={36} />
          <h2>No thread profiling results available</h2>
          <p>
            Complete a Thread Resource profiling session to view CPU,
            memory and thread measurements.
          </p>
        </section>
      ) : (
        <>
          <div className="stats-grid">
            <div className="metric-card">
              <Cpu size={22} />
              <div>
                <p>Raw CPU Usage</p>
                <h2>{formatPercent(cpu.raw_cpu_percent)}</h2>
              </div>
            </div>

            <div className="metric-card">
              <Activity size={22} />
              <div>
                <p>Process CPU Usage</p>
                <h2>{formatPercent(cpu.process_cpu_percent)}</h2>
              </div>
            </div>

            <div className="metric-card">
              <Database size={22} />
              <div>
                <p>Memory RSS</p>
                <h2>{formatBytes(memory.rss_bytes)}</h2>
              </div>
            </div>

            <div className="metric-card">
              <Server size={22} />
              <div>
                <p>Total Threads</p>
                <h2>
                  {Number(threadData.total_threads ?? 0).toLocaleString()}
                </h2>
              </div>
            </div>
          </div>

          <section className="dashboard-panel">
            <div className="page-heading">
              <div>
                <h2>Memory Performance</h2>
                <p>Memory consumption recorded in the latest completed session.</p>
              </div>
            </div>

            <div className="stats-grid">
              <div className="metric-card">
                <Database size={22} />
                <div>
                  <p>Resident Memory (RSS)</p>
                  <h2>{formatBytes(memory.rss_bytes)}</h2>
                </div>
              </div>

              <div className="metric-card">
                <Layers size={22} />
                <div>
                  <p>Virtual Memory (VMS)</p>
                  <h2>{formatBytes(memory.vms_bytes)}</h2>
                </div>
              </div>

              <div className="metric-card">
                <Activity size={22} />
                <div>
                  <p>Memory Percentage</p>
                  <h2>{formatPercent(memory.memory_percent)}</h2>
                </div>
              </div>
            </div>
          </section>

          <section className="dashboard-panel">
            <div className="page-heading">
              <div>
                <h2>Thread Overview</h2>
                <p>Thread activity recorded in the latest session.</p>
              </div>
            </div>

            <div className="stats-grid">
              <div className="metric-card">
                <Layers size={22} />
                <div>
                  <p>Total Threads</p>
                  <h2>{Number(threadData.total_threads ?? 0)}</h2>
                </div>
              </div>

              <div className="metric-card">
                <Activity size={22} />
                <div>
                  <p>Active Threads</p>
                  <h2>{Number(threadData.active_thread_count ?? 0)}</h2>
                </div>
              </div>

              <div className="metric-card">
                <Clock3 size={22} />
                <div>
                  <p>Inactive Threads</p>
                  <h2>
                    {Math.max(
                      0,
                      Number(threadData.total_threads ?? 0) -
                      Number(threadData.active_thread_count ?? 0)
                    )}
                  </h2>
                </div>
              </div>
            </div>
          </section>

          <section className="dashboard-panel">
            <div className="page-heading">
              <div>
                <h2>Thread Details</h2>
                <p>
                  Individual thread information from Session #{latestSession.session_id}.
                </p>
              </div>
            </div>

            {threads.length === 0 ? (
              <p>No individual thread records were returned.</p>
            ) : (
              <div className="table-container">
                <table className="sessions-table">
                  <thead>
                    <tr>
                      <th>Thread Name</th>
                      <th>Thread ID</th>
                      <th>Native ID</th>
                      <th>Status</th>
                      <th>Daemon</th>
                    </tr>
                  </thead>

                  <tbody>
                    {threads.map((thread, index) => (
                      <tr key={thread.thread_id ?? index}>
                        <td><strong>{thread.name || 'Unnamed thread'}</strong></td>
                        <td>{thread.thread_id ?? 'â€”'}</td>
                        <td>{thread.native_id ?? 'â€”'}</td>
                        <td>
                          <span className={
                            thread.is_alive
                              ? 'status-completed'
                              : 'status-failed'
                          }>
                            {thread.is_alive ? 'Alive' : 'Stopped'}
                          </span>
                        </td>
                        <td>{thread.is_daemon ? 'Yes' : 'No'}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </section>
        </>
      )}

      <section className="dashboard-panel">
        <div className="page-heading">
          <div>
            <h2>Thread Profiling Sessions</h2>
            <p>Historical thread resource measurements.</p>
          </div>
        </div>

        {threadSessions.length === 0 ? (
          <p>No completed thread profiling sessions are available yet.</p>
        ) : (
          <>
            <div className="stats-grid">
              <div className="metric-card">
                <Layers size={22} />
                <div>
                  <p>Completed Sessions</p>
                  <h2>{threadSessions.length}</h2>
                </div>
              </div>

              <div className="metric-card">
                <Activity size={22} />
                <div>
                  <p>Recorded Thread Count</p>
                  <h2>{threadSummary.total.toLocaleString()}</h2>
                </div>
              </div>

              <div className="metric-card">
                <Server size={22} />
                <div>
                  <p>Recorded Active Threads</p>
                  <h2>{threadSummary.active.toLocaleString()}</h2>
                </div>
              </div>
            </div>

            <div className="table-container">
              <table className="sessions-table">
                <thead>
                  <tr>
                    <th>Session</th>
                    <th>CPU Usage</th>
                    <th>Memory RSS</th>
                    <th>Total Threads</th>
                    <th>Duration</th>
                    <th>Created At</th>
                    <th>Details</th>
                  </tr>
                </thead>

                <tbody>
                  {threadSessions.map((result) => (
                    <tr key={result.id}>
                      <td>#{result.session_id}</td>
                      <td>
                        {formatPercent(result.metrics?.cpu?.raw_cpu_percent)}
                      </td>
                      <td>
                        {formatBytes(result.metrics?.memory?.rss_bytes)}
                      </td>
                      <td>
                        {result.metrics?.threads?.total_threads ?? 'â€”'}
                      </td>
                      <td>
                        {typeof result.duration_ms === 'number'
                          ? `${result.duration_ms.toFixed(2)} ms`
                          : 'â€”'}
                      </td>
                      <td>{formatDate(result.created_at)}</td>
                      <td>
                        <button
                          className="primary-button"
                          onClick={() =>
                            navigate(`/sessions/${result.session_id}`)
                          }
                        >
                          View Session
                        </button>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </>
        )}
      </section>
    </div>
  )
}
