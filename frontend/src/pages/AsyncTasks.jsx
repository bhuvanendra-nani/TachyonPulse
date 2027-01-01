import { useEffect, useMemo, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import {
  Activity,
  Clock3,
  CheckCircle2,
  AlertTriangle,
  RefreshCw,
  Zap,
  ListTodo,
} from 'lucide-react'
import { getResults } from '../services/api'

const formatMs = (value) =>
  typeof value === 'number' && Number.isFinite(value)
    ? `${value.toFixed(3)} ms`
    : 'â€”'

const formatDate = (value) => {
  if (!value) return 'ï¿½'

  const date = new Date(value)
  return Number.isNaN(date.getTime()) ? 'ï¿½' : date.toLocaleString()
}

const getStatusClass = (status) => {
  switch (status) {
    case 'completed':
      return 'status-completed'
    case 'running':
      return 'status-running'
    case 'waiting':
      return 'status-pending'
    case 'failed':
    case 'cancelled':
      return 'status-failed'
    default:
      return ''
  }
}

export default function AsyncTasks() {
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
        'Unable to load async profiling results.'
      )
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    loadResults()
  }, [])

  const asyncSessions = useMemo(
    () =>
      results.filter(
        (result) =>
          result.profiler_type === 'async' &&
          result.status === 'completed'
      ),
    [results]
  )

  const summary = useMemo(() => {
    return asyncSessions.reduce(
      (total, result) => {
        const metrics = result.metrics ?? {}

        total.tasks += Number(metrics.total_tasks ?? 0)
        total.completed += Number(metrics.completed_tasks ?? 0)
        total.running += Number(metrics.running_tasks ?? 0)
        total.waiting += Number(metrics.waiting_tasks ?? 0)
        total.failed += Number(metrics.failed_tasks ?? 0)
        total.cancelled += Number(metrics.cancelled_tasks ?? 0)
        total.slow += Number(metrics.slow_task_count ?? 0)

        return total
      },
      {
        tasks: 0,
        completed: 0,
        running: 0,
        waiting: 0,
        failed: 0,
        cancelled: 0,
        slow: 0,
      }
    )
  }, [asyncSessions])

  const slowTaskRows = useMemo(
    () =>
      asyncSessions.flatMap((result) =>
        (Array.isArray(result.metrics?.slow_tasks)
          ? result.metrics.slow_tasks
          : []
        ).map((task, index) => ({
          ...task,
          rowId: `${result.id}-${task.task_id ?? index}`,
          resultId: result.id,
          sessionId: result.session_id,
        }))
      ),
    [asyncSessions]
  )

  const eventLoopStats = useMemo(() => {
    const samples = asyncSessions
      .map((result) => result.metrics?.event_loop_delay)
      .filter(Boolean)

    const validAverages = samples
      .map((item) => item.average_delay_ms)
      .filter((value) => typeof value === 'number')

    const validMaximums = samples
      .map((item) => item.max_delay_ms)
      .filter((value) => typeof value === 'number')

    return {
      average:
        validAverages.length > 0
          ? validAverages.reduce((sum, value) => sum + value, 0) /
            validAverages.length
          : null,
      maximum:
        validMaximums.length > 0
          ? Math.max(...validMaximums)
          : null,
      thresholdExceeded: samples.some(
        (item) => item.threshold_exceeded === true
      ),
      sampleCount: samples.reduce(
        (sum, item) => sum + Number(item.sample_count ?? 0),
        0
      ),
    }
  }, [asyncSessions])

  return (
    <div className="dashboard-page">
      <div className="page-heading">
        <div>
          <h1>Async Task Profiler</h1>
          <p>
            Monitor asyncio task lifecycles, execution duration and event-loop delays.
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
          <AlertTriangle size={17} />
          {error}
        </div>
      )}

      <div className="stats-grid">
        <div className="metric-card">
          <ListTodo size={22} />
          <div>
            <p>Total Tasks</p>
            <h2>{summary.tasks.toLocaleString()}</h2>
          </div>
        </div>

        <div className="metric-card">
          <CheckCircle2 size={22} />
          <div>
            <p>Completed Tasks</p>
            <h2>{summary.completed.toLocaleString()}</h2>
          </div>
        </div>

        <div className="metric-card">
          <Activity size={22} />
          <div>
            <p>Active Tasks</p>
            <h2>{(summary.running + summary.waiting).toLocaleString()}</h2>
          </div>
        </div>

        <div className="metric-card">
          <Zap size={22} />
          <div>
            <p>Slow Tasks</p>
            <h2>{summary.slow.toLocaleString()}</h2>
          </div>
        </div>
      </div>

      <section className="dashboard-panel">
        <div className="page-heading">
          <div>
            <h2>Task Lifecycle Overview</h2>
            <p>Aggregated task states from completed async sessions.</p>
          </div>
        </div>

        <div className="stats-grid">
          {[
            ['Running', summary.running],
            ['Waiting', summary.waiting],
            ['Failed', summary.failed],
            ['Cancelled', summary.cancelled],
          ].map(([label, value]) => (
            <div className="metric-card" key={label}>
              <div>
                <p>{label} Tasks</p>
                <h2>{value.toLocaleString()}</h2>
              </div>
            </div>
          ))}
        </div>
      </section>

      <section className="dashboard-panel">
        <div className="page-heading">
          <div>
            <h2>Event Loop Performance</h2>
            <p>Scheduling delay measurements collected during async profiling.</p>
          </div>
          {eventLoopStats.thresholdExceeded && (
            <span className="status-failed">Threshold exceeded</span>
          )}
        </div>

        <div className="stats-grid">
          <div className="metric-card">
            <Clock3 size={22} />
            <div>
              <p>Average Delay</p>
              <h2>{formatMs(eventLoopStats.average)}</h2>
            </div>
          </div>

          <div className="metric-card">
            <AlertTriangle size={22} />
            <div>
              <p>Maximum Delay</p>
              <h2>{formatMs(eventLoopStats.maximum)}</h2>
            </div>
          </div>

          <div className="metric-card">
            <Activity size={22} />
            <div>
              <p>Delay Samples</p>
              <h2>{eventLoopStats.sampleCount.toLocaleString()}</h2>
            </div>
          </div>
        </div>
      </section>

      <section className="dashboard-panel">
        <div className="page-heading">
          <div>
            <h2>Slow Async Tasks</h2>
            <p>Tasks whose execution duration reached the configured threshold.</p>
          </div>
        </div>

        {loading ? (
          <p>Loading async profiling data...</p>
        ) : slowTaskRows.length === 0 ? (
          <div style={{ padding: 32, textAlign: 'center' }}>
            <Activity size={32} />
            <h3>No slow task records found</h3>
            <p>
              Complete an async profiling session to view slow task measurements.
            </p>
          </div>
        ) : (
          <div className="table-container">
            <table className="sessions-table">
              <thead>
                <tr>
                  <th>Task Name</th>
                  <th>Status</th>
                  <th>Duration</th>
                  <th>Started At</th>
                  <th>Completed At</th>
                  <th>Error</th>
                  <th>Session</th>
                </tr>
              </thead>

              <tbody>
                {slowTaskRows.map((task) => (
                  <tr key={task.rowId}>
                    <td>
                      <strong>{task.task_name || 'Unnamed task'}</strong>
                      <div style={{ opacity: 0.6, fontSize: 12 }}>
                        {task.task_id || 'ï¿½'}
                      </div>
                    </td>
                    <td>
                      <span className={getStatusClass(task.status)}>
                        {task.status || 'Unknown'}
                      </span>
                    </td>
                    <td>{formatMs(task.duration_ms)}</td>
                    <td>{formatDate(task.started_at)}</td>
                    <td>{formatDate(task.completed_at)}</td>
                    <td>{task.error || 'ï¿½'}</td>
                    <td>
                      <button
                        className="primary-button"
                        onClick={() =>
                          navigate(`/sessions/${task.sessionId}`)
                        }
                      >
                        #{task.sessionId}
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}

        {!loading && (
          <p style={{ marginTop: 14, opacity: 0.65, fontSize: 13 }}>
            Showing {slowTaskRows.length.toLocaleString()} slow task records
            across {asyncSessions.length} completed async sessions.
          </p>
        )}
      </section>

      <section className="dashboard-panel">
        <div className="page-heading">
          <div>
            <h2>Async Profiling Sessions</h2>
            <p>Review the sessions contributing to these measurements.</p>
          </div>
        </div>

        {asyncSessions.length === 0 ? (
          <p>No completed async profiling sessions are available yet.</p>
        ) : (
          <div className="table-container">
            <table className="sessions-table">
              <thead>
                <tr>
                  <th>Session</th>
                  <th>Total Tasks</th>
                  <th>Average Duration</th>
                  <th>Maximum Duration</th>
                  <th>Created At</th>
                  <th>Details</th>
                </tr>
              </thead>
              <tbody>
                {asyncSessions.map((result) => (
                  <tr key={result.id}>
                    <td>#{result.session_id}</td>
                    <td>
                      {Number(result.metrics?.total_tasks ?? 0).toLocaleString()}
                    </td>
                    <td>{formatMs(result.metrics?.average_duration_ms)}</td>
                    <td>{formatMs(result.metrics?.max_duration_ms)}</td>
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
        )}
      </section>
    </div>
  )
}
