"""Collect asyncio tasks and event-loop delays."""

import asyncio
import math
import time

from .task_tracker import TaskTracker


class AsyncCollector:
    """Track session-owned tasks and measure event-loop delays."""

    def __init__(self, tracker=None, event_loop_delay_threshold_ms=100.0):
        if (
            not isinstance(event_loop_delay_threshold_ms, (int, float))
            or isinstance(event_loop_delay_threshold_ms, bool)
            or not math.isfinite(event_loop_delay_threshold_ms)
            or event_loop_delay_threshold_ms < 0
        ):
            raise ValueError(
                "event_loop_delay_threshold_ms must be a finite non-negative number"
            )

        self.tracker = tracker if tracker is not None else TaskTracker()
        self.event_loop_delay_threshold_ms = float(
            event_loop_delay_threshold_ms
        )

    def register_task(self, task, session_id):
        """Register a task under its owning session."""

        if not isinstance(session_id, str) or not session_id.strip():
            raise ValueError("session_id must be a non-empty string")

        return self.tracker.register_task(
            task,
            session_id=session_id,
        )

    def collect_tasks(self, session_id):
        """Return only tasks registered to the requested session."""

        if not isinstance(session_id, str) or not session_id.strip():
            raise ValueError("session_id must be a non-empty string")

        return [
            record
            for record in self.tracker.get_all_tasks()
            if record.get("session_id") == session_id
        ]

    def discover_active_tasks(self):
        """Discover unfinished tasks without assigning session ownership."""

        current_task = asyncio.current_task()

        return [
            task
            for task in asyncio.all_tasks()
            if task is not current_task and not task.done()
        ]

    def register_active_tasks(self, session_id, excluded_tasks=None):
        """Register active tasks, excluding specified tasks."""

        excluded_tasks = excluded_tasks or set()
        registered = []

        for task in self.discover_active_tasks():
            if task in excluded_tasks:
                continue

            self.register_task(task, session_id)
            registered.append(task)

        return registered

    async def measure_event_loop_delay(self, interval=0.1, samples=10):
        """Measure event-loop scheduling delay and check its threshold."""

        if (
            not isinstance(interval, (int, float))
            or isinstance(interval, bool)
            or not math.isfinite(interval)
            or interval <= 0
        ):
            raise ValueError("interval must be a finite positive number")

        if (
            not isinstance(samples, int)
            or isinstance(samples, bool)
            or samples <= 0
        ):
            raise ValueError("samples must be a positive integer")

        interval = float(interval)
        delays = []
        expected_time = time.perf_counter() + interval

        for _ in range(samples):
            await asyncio.sleep(interval)

            actual_time = time.perf_counter()
            delay_ms = max(0.0, actual_time - expected_time) * 1000
            delays.append(round(delay_ms, 3))

            expected_time += interval

        max_delay_ms = round(max(delays), 3)

        return {
            "sample_count": len(delays),
            "average_delay_ms": round(sum(delays) / len(delays), 3),
            "max_delay_ms": max_delay_ms,
            "delays_ms": delays,
            "threshold_ms": self.event_loop_delay_threshold_ms,
            "threshold_exceeded": (
                max_delay_ms >= self.event_loop_delay_threshold_ms
            ),
        }