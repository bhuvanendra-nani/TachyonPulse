
"""Common integration interface for the asynchronous profiler."""

import asyncio
import contextvars
import time

from contextlib import contextmanager
from datetime import datetime, timezone

from .task_tracker import TaskTracker
from .async_collector import AsyncCollector
from .async_analyzer import AsyncAnalyzer


_sessions = {}
_active_loops = {}

_excluded_from_profiling = contextvars.ContextVar(
    "excluded_from_profiling",
    default=False,
)


def _normalize_session_id(session_id):
    """Normalize integer and string session IDs."""

    if isinstance(session_id, bool) or not isinstance(session_id, (str, int)):
        raise ValueError("session_id must be a non-empty string or integer")

    session_id = str(session_id)

    if not session_id.strip():
        raise ValueError("session_id must not be empty")

    return session_id


@contextmanager
def exclude_from_profiling():
    """Temporarily exclude newly created tasks from profiling."""

    token = _excluded_from_profiling.set(True)
    try:
        yield
    finally:
        _excluded_from_profiling.reset(token)


def _install_task_factory(loop, state):
    """Install or reuse a shared task factory for an event loop."""

    manager = _active_loops.get(loop)

    if manager is not None:
        manager["sessions"][state["session_id"]] = state
        state["loop_manager"] = manager
        return

    original_factory = loop.get_task_factory()

    manager = {
        "original_factory": original_factory,
        "task_factory": None,
        "sessions": {
            state["session_id"]: state,
        },
    }

    def profiling_task_factory(task_loop, coro, context=None, **kwargs):
        if original_factory is not None:
            task = original_factory(
                task_loop,
                coro,
                context=context,
                **kwargs,
            )
        else:
            task = asyncio.tasks.Task(
                coro,
                loop=task_loop,
                context=context,
                **kwargs,
            )

        task_context = (
            context if context is not None
            else contextvars.copy_context()
        )

        # Automatically track tasks only when ownership is unambiguous.
        if (
            not task_context.get(_excluded_from_profiling, False)
            and len(manager["sessions"]) == 1
        ):
            session_state = next(iter(manager["sessions"].values()))

            session_state["collector"].register_task(
                task,
                session_state["session_id"],
            )

        return task

    manager["task_factory"] = profiling_task_factory
    state["loop_manager"] = manager

    _active_loops[loop] = manager

    try:
        loop.set_task_factory(profiling_task_factory)
    except Exception:
        _active_loops.pop(loop, None)
        raise


def _restore_task_factory(loop, state):
    """Remove one session from the shared task factory."""

    manager = state.get("loop_manager")

    if manager is None:
        return

    manager["sessions"].pop(state["session_id"], None)
    state["loop_manager"] = None

    if manager["sessions"]:
        return

    if loop.get_task_factory() is manager["task_factory"]:
        loop.set_task_factory(manager["original_factory"])

    if _active_loops.get(loop) is manager:
        _active_loops.pop(loop, None)


def _timestamp():
    return datetime.now(timezone.utc).isoformat()


def start_profiling(session_id, config=None):
    """Start an asynchronous profiling session."""

    session_id = _normalize_session_id(session_id)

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
            "event_loop_delay_threshold_ms",
            100.0,
        ),
    )

    analyzer = AsyncAnalyzer(
        tracker=tracker,
        slow_task_threshold_ms=config.get(
            "slow_task_threshold_ms",
            1000,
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
        "loop": loop,
        "loop_manager": None,
    }

    _sessions[session_id] = state

    try:
        # Exclude the profiler's own monitoring task.
        with exclude_from_profiling():
            state["monitor_task"] = loop.create_task(
                _monitor_event_loop(state),
                name=f"async-profiler-monitor-{session_id}",
            )

        _install_task_factory(loop, state)

        # Register tasks that were already running.
                # Discover existing tasks only for the first active session.
        # Later sessions must not claim tasks owned by earlier sessions.
        if len(_sessions) == 1:
            collector.register_active_tasks(
                session_id,
                excluded_tasks={state["monitor_task"]},
            )

    except Exception:
        if state["loop_manager"] is not None:
            _restore_task_factory(loop, state)

        state["stop_event"].set()

        monitor_task = state.get("monitor_task")
        if monitor_task is not None:
            monitor_task.cancel()

        _sessions.pop(session_id, None)
        raise

    return {
        "session_id": session_id,
        "profiler_type": "async",
        "status": "running",
    }


def register_task(session_id, task):
    """Register an asyncio task under its profiling session."""

    session_id = _normalize_session_id(session_id)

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

    session_id = _normalize_session_id(session_id)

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

    session_id = _normalize_session_id(session_id)

    state = _sessions.get(session_id)

    if state is None:
        raise KeyError("profiling session not found")

    if state["status"] == "running":
        _restore_task_factory(state["loop"], state)

        state["stop_event"].set()

        try:
            await state["monitor_task"]
            state["status"] = "completed"

        except Exception as exc:
            state["status"] = "failed"
            state["error"] = type(exc).__name__

        finally:
            state["duration_ms"] = round(
                (time.perf_counter() - state["start_counter"]) * 1000,
                3,
            )

    return get_results(session_id)


def cleanup_session(session_id):
    """Release resources associated with a completed profiling session."""

    session_id = _normalize_session_id(session_id)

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
