
import { useEffect, useState } from 'react'
import { useNavigate, useParams } from 'react-router-dom'
import {
  ArrowLeft,
  Activity,
  Clock,
  Layers,
  Cpu,
  Database,
  Gauge,
  CheckCircle2,
  AlertCircle,
  Code2,
  Zap,
  ChevronDown,
  FileText,
} from 'lucide-react'

import { getSessionById, getSessionResults } from '../services/api'
import './SessionDetails.css'

const formatDate = (value) => {
  if (!value) return '—'

  const utcValue =
    typeof value === 'string' && !/(Z|[+-]\d{2}:\d{2})$/i.test(value)
      ? `${value}Z`
      : value

  const date = new Date(utcValue)

  return Number.isNaN(date.getTime())
    ? '—'
    : date.toLocaleString()
}

const formatBytes = (value) => {
  if (typeof value !== 'number' || !Number.isFinite(value)) return '—'
  if (value < 1024) return `${value} B`
  if (value < 1024 ** 2) return `${(value / 1024).toFixed(2)} KB`
  if (value < 1024 ** 3) return `${(value / 1024 ** 2).toFixed(2)} MB`
  return `${(value / 1024 ** 3).toFixed(2)} GB`
}

const formatLabel = (key) =>
  key
    .replace(/([a-z])([A-Z])/g, '$1 $2')
    .replace(/[_-]/g, ' ')
    .replace(/\b\w/g, (letter) => letter.toUpperCase())


const formatValue = (key, value) => {
  if (value === null || value === undefined) return '—'

  if (typeof value === 'number') {
    if (/percent|percentage/i.test(key)) {
      return `${value.toFixed(3)}%`
    }

    if (/(rss|vms|memory|bytes)/i.test(key)) {
      return formatBytes(value)
    }

    return Number.isInteger(value)
      ? value.toLocaleString()
      : value.toFixed(3)
  }

  if (typeof value === 'boolean') {
    return value ? 'Yes' : 'No'
  }

  if (Array.isArray(value)) {
    return value.map((item) => {
      if (item && typeof item === 'object') {
        return Object.entries(item)
          .map(([name, val]) => `${formatLabel(name)}: ${val}`)
          .join(' | ')
      }
      return String(item)
    }).join('\n')
  }

  if (typeof value === 'object') {
    return JSON.stringify(value)
  }

  return String(value)
}

const findMetric = (metrics, possibleKeys) => {
  for (const key of possibleKeys) {
    const value = metrics?.[key]
    if (typeof value === 'number' && Number.isFinite(value)) return value
  }
  return null
}


const getMetricCards = (result) => {
  const metrics = result?.metrics || {}
  const sessionDuration = result?.duration_ms
  const profilerType = result?.profiler_type

  if (profilerType === 'thread_resource') {
    const cpu = metrics.cpu || {}
    const memory = metrics.memory || {}
    const threads = metrics.threads || {}

    const cpuUsage =
      cpu.process_cpu_percent ??
      cpu.raw_cpu_percent ??
      metrics.process_cpu_percent ??
      metrics.cpu_percent

    const memoryRss =
      memory.rss_bytes ??
      metrics.rss_bytes ??
      memory.memory_rss

    const totalThreads =
      threads.total_threads ??
      metrics.total_threads

    const activeThreads =
      threads.active_thread_count ??
      metrics.active_thread_count

    return [
      {
        label: 'CPU Usage',
        value: typeof cpuUsage === 'number' ? `${cpuUsage.toFixed(3)}%` : '—',
        icon: Cpu,
      },
      {
        label: 'Memory RSS',
        value: typeof memoryRss === 'number' ? formatBytes(memoryRss) : '—',
        icon: Database,
      },
      {
        label: 'Total Threads',
        value: totalThreads ?? '—',
        icon: Layers,
      },
      {
        label: 'Active Threads',
        value: activeThreads ?? '—',
        icon: Activity,
      },
    ]
  }

  if (profilerType === 'async') {
    const delay = metrics.event_loop_delay || {}

    return [
      { label: 'Total Tasks', value: metrics.total_tasks ?? '—', icon: Layers },
      { label: 'Completed Tasks', value: metrics.completed_tasks ?? '—', icon: CheckCircle2 },
      { label: 'Failed Tasks', value: metrics.failed_tasks ?? '—', icon: AlertCircle },
      {
        label: 'Average Event Loop Delay',
        value:
          typeof delay.average_delay_ms === 'number'
            ? `${delay.average_delay_ms.toFixed(3)} ms`
            : '—',
        icon: Zap,
      },
    ]
  }

  if (profilerType === 'function') {
    const calls = findMetric(metrics, [
      'function_calls',
      'total_calls',
      'total_function_calls',
    ])

    const executionTime = sessionDuration

    return [
      { label: 'Function Calls', value: calls ?? '—', icon: Code2 },
      {
        label: 'Execution Time',
        value: executionTime === null ? '—' : `${executionTime.toFixed(3)} ms`,
        icon: Clock,
      },
    ]
  }

  return []
}



function MetricValue({ metricKey, value }) {
  if (value === null || value === undefined) {
    return <span>—</span>
  }

  if (Array.isArray(value)) {
    if (value.length === 0) {
      return <span>No records</span>
    }

    // Render function profiler results as a structured table.
    if (
      metricKey === 'functions' ||
      metricKey === 'slow_functions'
    ) {
      return (
        <div className="function-table-wrapper">
          <table className="function-results-table">
            <thead>
              <tr>
                <th>Function</th>
                <th>Calls</th>
                <th>Self Time (s)</th>
                <th>Total Time (s)</th>
                <th>Average (ms)</th>
                <th>Line</th>
              </tr>
            </thead>
            <tbody>
              {value.map((item, index) => (
                <tr key={`${item.filename}-${item.line_number}-${index}`}>
                  <td>
                    <strong>{item.function_name || 'Unknown'}</strong>
                    <small>{item.filename}</small>
                  </td>
                  <td>{item.call_count?.toLocaleString() ?? '—'}</td>
                  <td>{item.self_time_seconds?.toFixed(6) ?? '—'}</td>
                  <td>{item.total_time_seconds?.toFixed(6) ?? '—'}</td>
                  <td>{item.average_time_ms?.toFixed(3) ?? '—'}</td>
                  <td>{item.line_number ?? '—'}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )
    }

    return (
      <div className="metric-nested">
        {value.map((item, index) => (
          <pre key={index}>
            {JSON.stringify(item, null, 2)}
          </pre>
        ))}
      </div>
    )
  }

  if (typeof value === 'object') {
    return (
      <div className="metric-nested">
        {Object.entries(value).map(([key, nestedValue]) => (
          <div className="nested-metric" key={key}>
            <span>{formatLabel(key)}</span>
            <strong>
              {typeof nestedValue === 'object'
                ? JSON.stringify(nestedValue)
                : formatValue(key, nestedValue)}
            </strong>
          </div>
        ))}
      </div>
    )
  }

  return <span>{formatValue(metricKey, value)}</span>
}


function SessionDetails() {
  const { sessionId } = useParams()
  const navigate = useNavigate()

  const [session, setSession] = useState(null)
  const [results, setResults] = useState([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')

  useEffect(() => {
    let cancelled = false

    const loadDetails = async () => {
      try {
        setLoading(true)
        setError('')

        const [sessionData, resultsData] = await Promise.all([
          getSessionById(sessionId),
          getSessionResults(sessionId),
        ])

        if (cancelled) return

        setSession(sessionData)
        setResults(
          Array.isArray(resultsData)
            ? resultsData
            : Array.isArray(resultsData?.results)
              ? resultsData.results
              : []
        )
      } catch (err) {
        if (!cancelled) {
          setError(
            err.response?.data?.detail || 'Failed to load session details.'
          )
        }
      } finally {
        if (!cancelled) setLoading(false)
      }
    }

    loadDetails()

    return () => {
      cancelled = true
    }
  }, [sessionId])

  if (loading) {
    return (
      <div className="session-details-page">
        <p className="session-details-message">Loading session details...</p>
      </div>
    )
  }

  if (error) {
    return (
      <div className="session-details-page">
        <p className="session-details-error">{error}</p>
        <button className="session-details-back" onClick={() => navigate('/sessions')}>
          <ArrowLeft size={17} />
          Back to Sessions
        </button>
      </div>
    )
  }

  if (!session) {
    return (
      <div className="session-details-page">
        <p className="session-details-message">Session not found.</p>
        <button className="session-details-back" onClick={() => navigate('/sessions')}>
          <ArrowLeft size={17} />
          Back to Sessions
        </button>
      </div>
    )
  }

  const latestResult = results[0]
  const metricCards = latestResult ? getMetricCards(latestResult) : []

  return (
    <div className="session-details-page">
      <button className="session-details-back" onClick={() => navigate('/sessions')}>
        <ArrowLeft size={17} />
        Back to Sessions
      </button>

      <header className="session-details-heading">
        <div>
          <span className="session-details-eyebrow">PROFILING SESSION</span>
          <h1>Session #{session.id}</h1>
          <p>{session.project_name}</p>
        </div>

        <span className={`session-details-status ${session.status}`}>
          {session.status}
        </span>
      </header>

      <section className="session-details-info">
        <article className="session-info-card">
          <Layers size={21} />
          <div>
            <span>Profiler Type</span>
            <strong>{session.profiling_type || '—'}</strong>
          </div>
        </article>

        <article className="session-info-card">
          <Activity size={21} />
          <div>
            <span>Session Status</span>
            <strong>{session.status || '—'}</strong>
          </div>
        </article>

        <article className="session-info-card">
          <Clock size={21} />
          <div>
            <span>Started At</span>
            <strong>{formatDate(session.started_at)}</strong>
          </div>
        </article>

        <article className="session-info-card">
          <Clock size={21} />
          <div>
            <span>Ended At</span>
            <strong>{formatDate(session.ended_at)}</strong>
          </div>
        </article>
      </section>

      <section className="session-details-section">
        <div className="session-section-heading">
          <div>
            <span className="session-details-eyebrow">PERFORMANCE OVERVIEW</span>
            <h2>Profiler Metrics</h2>
          </div>
          {latestResult && (
            <span className="session-result-type">
              {latestResult.profiler_type}
            </span>
          )}
        </div>

        {metricCards.length > 0 ? (
          <div className="session-metric-grid">
            {metricCards.map((metric) => {
              const Icon = metric.icon

              return (
                <article className="session-metric-card" key={metric.label}>
                  <div className="session-metric-icon">
                    <Icon size={21} />
                  </div>
                  <span>{metric.label}</span>
                  <strong>{metric.value}</strong>
                </article>
              )
            })}
          </div>
        ) : (
          <div className="session-details-empty">
            <Gauge size={25} />
            <p>
              {results.length === 0
                ? 'Metrics will appear after profiling results are available.'
                : 'No supported overview metrics found for this profiler yet.'}
            </p>
          </div>
        )}
      </section>

      <section className="session-details-section">
        <div className="session-section-heading">
          <div>
            <span className="session-details-eyebrow">SESSION OUTPUT</span>
            <h2>Profiling Results</h2>
          </div>
          <span className="session-result-count">
            {results.length} {results.length === 1 ? 'result' : 'results'}
          </span>
        </div>

        {results.length === 0 ? (
          <div className="session-details-empty">
            <FileText size={25} />
            <p>No profiling results available yet.</p>
          </div>
        ) : (
          <div className="session-results-list">
            {results.map((result) => (
              <article className="session-result-card" key={result.id}>
                <div className="session-result-header">
                  <div>
                    <span className="session-result-id">RESULT #{result.id}</span>
                    <h3>{result.profiler_type || 'Profiler result'}</h3>
                  </div>

                  <span className={`session-details-status ${result.status}`}>
                    {result.status}
                  </span>
                </div>

                <div className="session-result-meta">
                  <div>
                    <span>Duration</span>
                    <strong>
                      {typeof result.duration_ms === 'number'
                        ? `${result.duration_ms.toFixed(2)} ms`
                        : '—'}
                    </strong>
                  </div>
                  <div>
                    <span>Created At</span>
                    <strong>{formatDate(result.created_at)}</strong>
                  </div>
                </div>

                <details className="session-metrics-details">
                  <summary>
                    <span>View detailed metrics</span>
                    <ChevronDown size={18} />
                  </summary>

                  {result.metrics && Object.keys(result.metrics).length > 0 ? (
                    <div className="session-all-metrics">
                      {Object.entries(result.metrics).map(([key, value]) => (
                        <div className="session-detail-metric" key={key}>
                          <span>{formatLabel(key)}</span>
                          <MetricValue metricKey={key} value={value} />
                        </div>
                      ))}
                    </div>
                  ) : (
                    <p className="session-no-metrics">No detailed metrics available.</p>
                  )}
                </details>
              </article>
            ))}
          </div>
        )}
      </section>
    </div>
  )
}

export default SessionDetails
