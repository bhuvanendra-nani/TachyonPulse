
import { useEffect, useMemo, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import {
  Activity,
  Clock3,
  Code2,
  Search,
  RefreshCw,
  Zap,
  AlertCircle,
} from 'lucide-react'
import { getResults } from '../services/api'

const formatTime = (seconds) => {
  const value = Number(seconds ?? 0)
  return Number.isFinite(value) ? `${(value * 1000).toFixed(3)} ms` : '—'
}

const formatFileName = (filename) => {
  if (!filename) return 'Unknown file'
  return filename.split(/[\\/]/).pop()
}

export default function Functions() {
  const navigate = useNavigate()

  const [results, setResults] = useState([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [search, setSearch] = useState('')
  const [sortBy, setSortBy] = useState('total_time_seconds')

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
        'Unable to load function profiling results.'
      )
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    loadResults()
  }, [])

  const functionRows = useMemo(() => {
    return results.flatMap((result) => {
      if (
        result.profiler_type !== 'function' ||
        result.status !== 'completed' ||
        !Array.isArray(result.metrics?.functions)
      ) {
        return []
      }

      return result.metrics.functions.map((fn, index) => ({
        ...fn,
        resultId: result.id,
        sessionId: result.session_id,
        createdAt: result.created_at,
        rowId: `${result.id}-${index}`,
      }))
    })
  }, [results])

  const filteredFunctions = useMemo(() => {
    const query = search.trim().toLowerCase()

    return functionRows
      .filter((fn) => {
        if (!query) return true

        return (
          fn.function_name?.toLowerCase().includes(query) ||
          fn.filename?.toLowerCase().includes(query) ||
          String(fn.sessionId).includes(query)
        )
      })
      .sort(
        (a, b) =>
          Number(b[sortBy] ?? 0) - Number(a[sortBy] ?? 0)
      )
  }, [functionRows, search, sortBy])

  const summary = useMemo(() => {
    const functionSessions = results.filter(
      (result) =>
        result.profiler_type === 'function' &&
        result.status === 'completed' &&
        Array.isArray(result.metrics?.functions)
    )

    return {
      sessions: functionSessions.length,
      functions: functionRows.length,
      calls: functionSessions.reduce(
        (total, result) =>
          total + Number(result.metrics?.total_calls ?? 0),
        0
      ),
      slow: functionSessions.reduce(
        (total, result) =>
          total +
          Number(
            result.metrics?.slow_function_count ??
            result.metrics?.slow_functions?.length ??
            0
          ),
        0
      ),
    }
  }, [results, functionRows])

  return (
    <div className="dashboard-page">
      <div className="page-heading">
        <div>
          <h1>Function Profiler</h1>
          <p>Explore function execution performance across profiling sessions.</p>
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

      <div className="stats-grid">
        <div className="metric-card">
          <Code2 size={22} />
          <div>
            <p>Function Samples</p>
            <h2>{summary.functions.toLocaleString()}</h2>
          </div>
        </div>

        <div className="metric-card">
          <Activity size={22} />
          <div>
            <p>Total Function Calls</p>
            <h2>{summary.calls.toLocaleString()}</h2>
          </div>
        </div>

        <div className="metric-card">
          <Zap size={22} />
          <div>
            <p>Slow Function Samples</p>
            <h2>{summary.slow.toLocaleString()}</h2>
          </div>
        </div>

        <div className="metric-card">
          <Clock3 size={22} />
          <div>
            <p>Profiled Sessions</p>
            <h2>{summary.sessions.toLocaleString()}</h2>
          </div>
        </div>
      </div>

      <section className="dashboard-panel">
        <div className="page-heading">
          <div>
            <h2>Function Execution Details</h2>
            <p>
              Individual function measurements from completed profiling sessions.
            </p>
          </div>
        </div>

        <div
          style={{
            display: 'flex',
            gap: 12,
            flexWrap: 'wrap',
            marginBottom: 20,
          }}
        >
          <div style={{ flex: '1 1 240px', position: 'relative' }}>
            <Search
              size={17}
              style={{
                position: 'absolute',
                left: 12,
                top: '50%',
                transform: 'translateY(-50%)',
                opacity: 0.6,
              }}
            />
            <input
              className="search-box"
              style={{ width: '100%', paddingLeft: 38 }}
              placeholder="Search function, file or session..."
              value={search}
              onChange={(event) => setSearch(event.target.value)}
            />
          </div>

          <select
            className="search-box"
            value={sortBy}
            onChange={(event) => setSortBy(event.target.value)}
          >
            <option value="total_time_seconds">Highest total time</option>
            <option value="self_time_seconds">Highest self time</option>
            <option value="call_count">Most calls</option>
            <option value="average_time_ms">Highest average time</option>
          </select>
        </div>

        {error && (
          <div className="error-message">
            <AlertCircle size={17} />
            {error}
          </div>
        )}

        {loading ? (
          <p>Loading function profiling data...</p>
        ) : filteredFunctions.length === 0 ? (
          <div style={{ padding: 32, textAlign: 'center' }}>
            <Code2 size={32} />
            <h3>No function results found</h3>
            <p>
              Complete a function profiling session to see execution details here.
            </p>
          </div>
        ) : (
          <div className="table-container">
            <table className="sessions-table">
              <thead>
                <tr>
                  <th>Function</th>
                  <th>File</th>
                  <th>Calls</th>
                  <th>Self Time</th>
                  <th>Total Time</th>
                  <th>Average</th>
                  <th>Session</th>
                </tr>
              </thead>

              <tbody>
                {filteredFunctions.map((fn) => (
                  <tr key={fn.rowId}>
                    <td>
                      <strong>{fn.function_name || 'Unknown'}</strong>
                      <div style={{ opacity: 0.6, fontSize: 12 }}>
                        Line {fn.line_number ?? '—'}
                      </div>
                    </td>
                    <td title={fn.filename}>
                      {formatFileName(fn.filename)}
                    </td>
                    <td>{Number(fn.call_count ?? 0).toLocaleString()}</td>
                    <td>{formatTime(fn.self_time_seconds)}</td>
                    <td>{formatTime(fn.total_time_seconds)}</td>
                    <td>
                      {Number(fn.average_time_ms ?? 0).toFixed(4)} ms
                    </td>
                    <td>
                      <button
                        className="primary-button"
                        onClick={() =>
                          navigate(`/sessions/${fn.sessionId}`)
                        }
                      >
                        #{fn.sessionId}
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
            Showing {filteredFunctions.length.toLocaleString()} of{' '}
            {functionRows.length.toLocaleString()} function samples.
          </p>
        )}
      </section>
    </div>
  )
}
