# Thread & Resource Monitoring (`app.monitoring`)

Provides thread enumeration alongside process-level CPU and memory metrics for TachyonPulse profiling sessions (`profiler_type: "thread_resource"`).

## Module Architecture

- **`thread_monitor.py` — `ThreadMonitor`**: Uses `threading.enumerate()` and `threading.active_count()` to capture active thread counts and per-thread metadata.
- **`cpu_monitor.py` — `CPUMonitor`**: Uses `psutil.Process()` to prime a baseline via `cpu_percent(interval=None)` and report normalized (`0.0–100.0` divided by logical core count) and raw process CPU percentages.
- **`memory_monitor.py` — `MemoryMonitor`**: Uses `psutil.Process()` to collect `rss_bytes`, `vms_bytes`, and `memory_percent`.
- **`resource_collector.py` — `ResourceCollector`**: Tracks per-session lifecycle states (`pending`, `running`, `completed`, `failed`), measures duration via `time.perf_counter()`, and builds JSON-serializable `ProfilerResult` envelopes. Defines `TypedDict` schemas and contract constants.
- **`__init__.py`**: Exposes module-level `start_profiling`, `stop_profiling`, and `get_results` bound to the default `ResourceCollector` instance, plus `PROFILER_TYPE`, `ResourceCollector`, `ThreadMonitor`, `CPUMonitor`, and `MemoryMonitor`.

Process-level CPU and memory snapshots are kept strictly separate from per-thread entries. No monitoring module writes to stdout via `print()`.

## Public API

Importable from either `app.monitoring` or `app.monitoring.resource_collector`:

```python
start_profiling(session_id: str, config: dict | None = None) -> None
stop_profiling(session_id: str) -> None
get_results(session_id: str) -> dict
```

### Lifecycle & Error Handling

- Internal session states: `"pending"`, `"running"`, `"completed"`, `"failed"`.
- Passing an empty or non-string `session_id` to `start_profiling` raises `ValueError`.
- Calling `stop_profiling` on an unknown `session_id` marks that session as `"failed"`.
- Double-stopping a `"completed"` or `"failed"` session is a safe no-op that preserves the existing result.
- Calling `get_results` on an unknown or incomplete session never raises; it returns a JSON-serializable envelope with `status: "failed"`.

## Result JSON Schema

```json
{
  "session_id": "string",
  "profiler_type": "thread_resource",
  "status": "completed",
  "duration_ms": 12.34,
  "metrics": {
    "timestamp": 1700000000.0,
    "threads": {
      "active_thread_count": 4,
      "total_threads": 4,
      "threads": [
        {
          "thread_id": 12345,
          "native_id": 12345,
          "name": "MainThread",
          "is_alive": true,
          "is_daemon": false
        }
      ]
    },
    "cpu": {
      "process_cpu_percent": 12.5,
      "raw_cpu_percent": 100.0
    },
    "memory": {
      "rss_bytes": 18096128,
      "vms_bytes": 11874304,
      "memory_percent": 0.11
    }
  }
}
```
