"""Collect asyncio task information and event-loop delays."""

import asyncio
import time

from .task_tracker import TaskTracker


class AsyncCollector:
    """Discover active asyncio tasks and measure event-loop delays."""

    def __init__(self, tracker=None):
        self.tracker = tracker if tracker is not None else TaskTracker()

    def collect_tasks(self, session_id=None):
        """Discover and register active tasks, excluding this collector."""
        current_task = asyncio.current_task()
        active_tasks = asyncio.all_tasks()
        collected = []

        for task in active_tasks:
            if task is current_task or task.done():
                continue

            task_id = str(id(task))

            if self.tracker.get_task(task_id) is None:
                self.tracker.register_task(task, session_id=session_id)

            record = self.tracker.get_task(task_id)

            if record is not None:
                collected.append(record)

        return collected

    async def measure_event_loop_delay(self, interval=0.1, samples=10):
        """Measure event-loop scheduling delay in milliseconds."""
        if interval <= 0:
            raise ValueError("interval must be greater than zero")

        if not isinstance(samples, int) or isinstance(samples, bool) or samples <= 0:
            raise ValueError("samples must be a positive integer")

        delays = []
        expected_time = time.perf_counter() + interval

        for _ in range(samples):
            await asyncio.sleep(interval)

            actual_time = time.perf_counter()
            delay_ms = max(0.0, actual_time - expected_time) * 1000
            delays.append(round(delay_ms, 3))

            expected_time += interval

        return {
            "sample_count": len(delays),
            "average_delay_ms": round(sum(delays) / len(delays), 3),
            "max_delay_ms": round(max(delays), 3),
            "delays_ms": delays,
        }
