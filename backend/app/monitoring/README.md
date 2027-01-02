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
start_profiling(session_id: int | str, config: dict | None = None) -> None
stop_profiling(session_id: int | str) -> None
get_results(session_id: int | str) -> dict
```

### Configuration

Pass an optional `config` dictionary to `start_profiling(session_id, config)` to target an external process by PID:

- `config={"pid": <int>}`: Targets the specified process ID instead of the current process.
- When `config` is `None`, omits `"pid"`, or sets `"pid": None`, monitors default to the current process (`os.getpid()`).
- **Validation rules**: `pid` must be a positive integer (`int`, `pid > 0`) or `None`. Passing a `bool`, a value `<= 0`, or any non-`int` value (e.g., `"1234"`) raises `ValueError`.

### External PID Behavior

- **`CPUMonitor(pid)`** and **`MemoryMonitor(pid)`**: Instantiate `psutil.Process(pid)` when `pid` is provided, collecting CPU and memory metrics for the target process.
- **`ThreadMonitor(pid)`**: Preserves `threading.enumerate()` and `threading.active_count()` when monitoring the current process (`pid is None` or `pid == os.getpid()`). For external PIDs, it switches to `psutil.Process(pid).threads()` and `psutil.Process(pid).num_threads()`, mapping each OS thread into the same `ThreadInfo` JSON schema with `name: "os-thread-<id>"`, `thread_id == native_id` (the OS thread ID), `is_alive: true`, and `is_daemon: false`.

### Lifecycle & Error Handling

- Internal session states: `"pending"`, `"running"`, `"completed"`, `"failed"`.
- Passing a `bool`, empty string, or other invalid `session_id` raises `ValueError`.
- Passing an invalid `pid` in `config` to `start_profiling` raises `ValueError`.
- `psutil.NoSuchProcess` and `psutil.AccessDenied` raised during `start_profiling` or `stop_profiling` are caught cleanly, marking the session `status="failed"` with a valid fallback `ProfilerResult` envelope returned by `get_results(session_id)`.
- Calling `stop_profiling` on an unknown `session_id` marks that session as `"failed"`.
- Double-stopping a `"completed"` or `"failed"` session is a safe no-op that preserves the existing result.
- Calling `get_results` on an unknown or incomplete session never raises; it returns a JSON-serializable envelope with `status: "failed"`.

### Usage Example (External PID)

```python
import time
from app.monitoring import get_results, start_profiling, stop_profiling

target_pid = 12345  # PID of a running external Python process

start_profiling(201, {"pid": target_pid})
time.sleep(0.2)
stop_profiling(201)

result = get_results(201)
# result["status"] -> "completed" (or "failed" if PID exited / access denied)
```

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
