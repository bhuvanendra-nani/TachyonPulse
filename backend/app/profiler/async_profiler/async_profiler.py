"""Common integration interface for the asynchronous profiler."""

import asyncio
import time
from datetime import UTC, datetime

from .async_analyzer import AsyncAnalyzer
from .async_collector import AsyncCollector
from .task_tracker import TaskTracker

_sessions = {}


def _timestamp():
    return datetime.now(UTC).isoformat()


def start_profiling(session_id, config=None):
    """Start an asynchronous profiling session."""
    if not isinstance(session_id, str) or not session_id.strip():
        raise ValueError("session_id must be a non-empty string")

    if config is None:
        config = {}

    if not isinstance(config, dict):
        raise TypeError("config must be a dictionary")

    if session_id in _sessions:
        raise ValueError("session_id has already been used")

    loop = asyncio.get_running_loop()

    tracker = TaskTracker()
    collector = AsyncCollector(
        tracker=tracker,
        event_loop_delay_threshold_ms=config.get(
            "event_loop_delay_threshold_ms", 100.0
        ),
    )
    analyzer = AsyncAnalyzer(
        tracker=tracker,
        slow_task_threshold_ms=config.get(
            "slow_task_threshold_ms", 1000
        ),
    )

    state = {
        "session_id": session_id,
        "profiler_type": "async",
        "status": "running",
        "started_at": _timestamp(),
        "start_counter": time.perf_counter(),
        "duration_ms": None,
        "tracker": tracker,
        "collector": collector,
        "analyzer": analyzer,
        "stop_event": asyncio.Event(),
        "monitor_task": None,
        "delays_ms": [],
        "config": dict(config),
        "error": None,
    }

    _sessions[session_id] = state

    state["monitor_task"] = loop.create_task(
        _monitor_event_loop(state),
        name=f"async-profiler-monitor-{session_id}",
    )

    return {
        "session_id": session_id,
        "profiler_type": "async",
        "status": "running",
    }


def register_task(session_id, task):
    """Register an asyncio task under its profiling session."""
    state = _sessions.get(session_id)

    if state is None:
        raise KeyError("profiling session not found")

    if state["status"] != "running":
        raise RuntimeError("profiling session is not running")

    return state["collector"].register_task(task, session_id)


async def _monitor_event_loop(state):
    """Collect event-loop delay samples until profiling stops."""
    interval = state["config"].get("event_loop_interval", 0.1)
    samples = state["config"].get("event_loop_samples", 1)

    while not state["stop_event"].is_set():
        result = await state["collector"].measure_event_loop_delay(
            interval=interval,
            samples=samples,
        )
        state["delays_ms"].extend(result["delays_ms"])


def _get_event_loop_metrics(state):
    delays = state["delays_ms"]
    threshold = state["collector"].event_loop_delay_threshold_ms

    if not delays:
        maximum = None
        average = None
    else:
        maximum = round(max(delays), 3)
        average = round(sum(delays) / len(delays), 3)

    return {
        "sample_count": len(delays),
        "average_delay_ms": average,
        "max_delay_ms": maximum,
        "delays_ms": list(delays),
        "threshold_ms": threshold,
        "threshold_exceeded": (
            maximum >= threshold if maximum is not None else False
        ),
    }


def get_results(session_id):
    """Return the common profiling result structure."""
    state = _sessions.get(session_id)

    if state is None:
        raise KeyError("profiling session not found")

    if state["duration_ms"] is None:
        duration_ms = round(
            (time.perf_counter() - state["start_counter"]) * 1000,
            3,
        )
    else:
        duration_ms = state["duration_ms"]

    metrics = state["analyzer"].generate_report(
        session_id=session_id,
        event_loop_metrics=_get_event_loop_metrics(state),
    )

    return {
        "session_id": session_id,
        "profiler_type": "async",
        "status": state["status"],
        "timestamp": _timestamp(),
        "duration_ms": duration_ms,
        "metrics": metrics,
    }


async def stop_profiling(session_id):
    """Stop event-loop monitoring and finish the profiling session."""
    state = _sessions.get(session_id)

    if state is None:
        raise KeyError("profiling session not found")

    if state["status"] == "running":
        state["stop_event"].set()

        try:
            await state["monitor_task"]
            state["status"] = "completed"
        except Exception as exc:  # noqa: BLE001 - record monitor task failures
            state["status"] = "failed"
            state["error"] = type(exc).__name__

        state["duration_ms"] = round(
            (time.perf_counter() - state["start_counter"]) * 1000,
            3,
        )

    return get_results(session_id)
def cleanup_session(session_id):
    """Release resources associated with a completed profiling session."""
    state = _sessions.get(session_id)

    if state is None:
        raise KeyError("profiling session not found")

    if state["status"] == "running":
        raise RuntimeError("cannot clean up a running profiling session")

    active_tasks = state["tracker"].get_tasks_by_status("running")
    waiting_tasks = state["tracker"].get_tasks_by_status("waiting")

    if active_tasks or waiting_tasks:
        raise RuntimeError("cannot clean up while tracked tasks are active")

    state["tracker"].clear()
    state["delays_ms"].clear()
    state["monitor_task"] = None

    del _sessions[session_id]

    return True
