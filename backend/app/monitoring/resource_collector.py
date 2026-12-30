"""Coordinator and schema definitions for thread, CPU, and memory monitoring."""

import threading
import time
from typing import Any, Literal, TypedDict

import psutil

from app.monitoring.cpu_monitor import CPUMonitor
from app.monitoring.memory_monitor import MemoryMonitor
from app.monitoring.thread_monitor import ThreadMonitor

PROFILER_TYPE = "thread_resource"

SESSION_STATUS_PENDING = "pending"
SESSION_STATUS_RUNNING = "running"
SESSION_STATUS_COMPLETED = "completed"
SESSION_STATUS_FAILED = "failed"

SessionId = int | str
SessionStatus = Literal["pending", "running", "completed", "failed"]
ResultStatus = Literal["completed", "failed"]

VALID_SESSION_STATUSES: frozenset[str] = frozenset(
    {
        SESSION_STATUS_PENDING,
        SESSION_STATUS_RUNNING,
        SESSION_STATUS_COMPLETED,
        SESSION_STATUS_FAILED,
    }
)
VALID_RESULT_STATUSES: frozenset[str] = frozenset(
    {
        SESSION_STATUS_COMPLETED,
        SESSION_STATUS_FAILED,
    }
)


class ThreadInfo(TypedDict):
    """Per-thread metadata entry."""

    thread_id: int | None
    native_id: int | None
    name: str
    is_alive: bool
    is_daemon: bool


class ThreadSnapshot(TypedDict):
    """Snapshot of active thread counts and per-thread metadata."""

    active_thread_count: int
    total_threads: int
    threads: list[ThreadInfo]


class CPUSnapshot(TypedDict):
    """Process-level CPU utilization metrics."""

    process_cpu_percent: float
    raw_cpu_percent: float


class MemorySnapshot(TypedDict):
    """Process-level memory utilization metrics."""

    rss_bytes: int
    vms_bytes: int
    memory_percent: float


class ResourceMetrics(TypedDict):
    """Combined thread and process-level resource metrics snapshot."""

    timestamp: float
    threads: ThreadSnapshot
    cpu: CPUSnapshot
    memory: MemorySnapshot


class ProfilerResult(TypedDict):
    """Common result envelope returned by get_results."""

    session_id: SessionId
    profiler_type: str
    status: ResultStatus
    duration_ms: float
    metrics: ResourceMetrics


def _validate_session_id(session_id: Any) -> SessionId:
    """Validate that session_id is a non-bool int or a non-empty string."""
    if isinstance(session_id, bool):
        raise ValueError("session_id must be an int (not bool) or a non-empty string")
    if isinstance(session_id, int):
        return session_id
    if isinstance(session_id, str) and session_id.strip():
        return session_id
    raise ValueError("session_id must be an int (not bool) or a non-empty string")


def _validate_pid(pid: Any) -> int | None:
    """Validate that pid is a positive integer (not bool) or None."""
    if pid is not None and (
        isinstance(pid, bool) or not isinstance(pid, int) or pid <= 0
    ):
        raise ValueError("pid must be a positive integer or None")
    return pid


def _empty_metrics() -> ResourceMetrics:
    """Return a zeroed, schema-compliant metrics snapshot for failed sessions."""
    return {
        "timestamp": time.time(),
        "threads": {
            "active_thread_count": 0,
            "total_threads": 0,
            "threads": [],
        },
        "cpu": {
            "process_cpu_percent": 0.0,
            "raw_cpu_percent": 0.0,
        },
        "memory": {
            "rss_bytes": 0,
            "vms_bytes": 0,
            "memory_percent": 0.0,
        },
    }


def _build_failed_result(
    session_id: SessionId, duration_ms: float = 0.0
) -> ProfilerResult:
    """Build a failed ProfilerResult envelope matching the locked contract."""
    return {
        "session_id": session_id,
        "profiler_type": PROFILER_TYPE,
        "status": SESSION_STATUS_FAILED,
        "duration_ms": round(float(duration_ms), 2),
        "metrics": _empty_metrics(),
    }


class ResourceCollector:
    """Aggregates thread and system resource metrics across profiling sessions."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._sessions: dict[SessionId, dict[str, Any]] = {}

    def get_session_status(self, session_id: SessionId) -> str | None:
        """Return the internal lifecycle status for a session, if known."""
        _validate_session_id(session_id)
        with self._lock:
            session = self._sessions.get(session_id)
            return session["status"] if session is not None else None

    def start_profiling(
        self, session_id: SessionId, config: dict[str, Any] | None = None
    ) -> None:
        """Start monitoring for a profiling session."""
        _validate_session_id(session_id)
        pid = config.get("pid") if isinstance(config, dict) and "pid" in config else None
        _validate_pid(pid)

        with self._lock:
            session: dict[str, Any] = {
                "status": SESSION_STATUS_PENDING,
                "config": dict(config) if isinstance(config, dict) else {},
                "pid": pid,
                "start_perf": None,
                "duration_ms": 0.0,
                "cpu_monitor": None,
                "memory_monitor": None,
                "thread_monitor": None,
                "result": None,
            }
            self._sessions[session_id] = session

            try:
                cpu_monitor = CPUMonitor(pid=pid)
                memory_monitor = MemoryMonitor(pid=pid)
                thread_monitor = ThreadMonitor(pid=pid)
                cpu_monitor.start()
                session["cpu_monitor"] = cpu_monitor
                session["memory_monitor"] = memory_monitor
                session["thread_monitor"] = thread_monitor
                session["start_perf"] = time.perf_counter()
                session["status"] = SESSION_STATUS_RUNNING
            except (psutil.NoSuchProcess, psutil.AccessDenied):
                session["duration_ms"] = 0.0
                session["status"] = SESSION_STATUS_FAILED
                session["result"] = _build_failed_result(session_id, 0.0)
            except Exception:
                session["duration_ms"] = 0.0
                session["status"] = SESSION_STATUS_FAILED
                session["result"] = _build_failed_result(session_id, 0.0)

    def stop_profiling(self, session_id: SessionId) -> None:
        """Stop monitoring for a profiling session and capture its result snapshot."""
        _validate_session_id(session_id)

        with self._lock:
            session = self._sessions.get(session_id)
            if session is None:
                self._sessions[session_id] = {
                    "status": SESSION_STATUS_FAILED,
                    "config": {},
                    "pid": None,
                    "start_perf": None,
                    "duration_ms": 0.0,
                    "cpu_monitor": None,
                    "memory_monitor": None,
                    "thread_monitor": None,
                    "result": _build_failed_result(session_id),
                }
                return

            if session["status"] != SESSION_STATUS_RUNNING:
                # Ignore double-stop on completed/failed sessions; preserve existing result.
                return

            start_perf: float | None = session["start_perf"]
            duration_ms = (
                round((time.perf_counter() - start_perf) * 1000.0, 2)
                if start_perf is not None
                else 0.0
            )
            cpu_monitor: CPUMonitor = session["cpu_monitor"]
            memory_monitor: MemoryMonitor = session["memory_monitor"]
            thread_monitor: ThreadMonitor = session["thread_monitor"]

            try:
                metrics: ResourceMetrics = {
                    "timestamp": time.time(),
                    "threads": thread_monitor.collect(),  # type: ignore[typeddict-item]
                    "cpu": cpu_monitor.collect(),  # type: ignore[typeddict-item]
                    "memory": memory_monitor.collect(),  # type: ignore[typeddict-item]
                }
                result: ProfilerResult = {
                    "session_id": session_id,
                    "profiler_type": PROFILER_TYPE,
                    "status": SESSION_STATUS_COMPLETED,
                    "duration_ms": duration_ms,
                    "metrics": metrics,
                }
                session["duration_ms"] = duration_ms
                session["result"] = result
                session["status"] = SESSION_STATUS_COMPLETED
            except (psutil.NoSuchProcess, psutil.AccessDenied):
                session["duration_ms"] = duration_ms
                session["result"] = _build_failed_result(session_id, duration_ms)
                session["status"] = SESSION_STATUS_FAILED
            except Exception:
                session["duration_ms"] = duration_ms
                session["result"] = _build_failed_result(session_id, duration_ms)
                session["status"] = SESSION_STATUS_FAILED

    def get_results(self, session_id: SessionId) -> dict[str, Any]:
        """Return the JSON-serializable result envelope for a session."""
        _validate_session_id(session_id)

        with self._lock:
            session = self._sessions.get(session_id)
            if session is None or session["result"] is None:
                return dict(_build_failed_result(session_id))
            return dict(session["result"])


_default_collector = ResourceCollector()


def start_profiling(
    session_id: SessionId, config: dict[str, Any] | None = None
) -> None:
    """Start monitoring using the default ResourceCollector instance."""
    _default_collector.start_profiling(session_id, config)


def stop_profiling(session_id: SessionId) -> None:
    """Stop monitoring using the default ResourceCollector instance."""
    _default_collector.stop_profiling(session_id)


def get_results(session_id: SessionId) -> dict[str, Any]:
    """Return results using the default ResourceCollector instance."""
    return _default_collector.get_results(session_id)
