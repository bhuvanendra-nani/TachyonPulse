"""Coordinator and schema definitions for thread, CPU, and memory monitoring."""

from typing import Any, Literal, TypedDict

PROFILER_TYPE = "thread_resource"

SESSION_STATUS_PENDING = "pending"
SESSION_STATUS_RUNNING = "running"
SESSION_STATUS_COMPLETED = "completed"
SESSION_STATUS_FAILED = "failed"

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

    session_id: str
    profiler_type: str
    status: ResultStatus
    duration_ms: float
    metrics: ResourceMetrics


class ResourceCollector:
    """Aggregates thread and system resource metrics into a unified report."""

    def start(self, session_id: str) -> None:
        """Start monitoring for a profiling session."""
        raise NotImplementedError

    def stop(self) -> None:
        """Stop monitoring for the active session."""
        raise NotImplementedError

    def collect(self) -> dict[str, Any]:
        """Return a combined JSON-serializable metrics snapshot."""
        raise NotImplementedError
