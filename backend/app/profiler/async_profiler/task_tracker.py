"""Track asyncio task lifecycle and execution duration."""

import asyncio
import time
from datetime import datetime, timezone


class TaskTracker:
    """Maintain task information and lifecycle history."""

    def __init__(self):
        self._tasks = {}

    @staticmethod
    def _timestamp():
        return datetime.now(timezone.utc).isoformat()

    def register_task(self, task, session_id=None):
        if not isinstance(task, asyncio.Task):
            raise TypeError("task must be an asyncio.Task")

        task_id = str(id(task))

        if task_id in self._tasks:
            return task_id

        self._tasks[task_id] = {
            "record": {
                "task_id": task_id,
                "task_name": task.get_name(),
                "session_id": session_id,
                "status": "running",
                "started_at": self._timestamp(),
                "completed_at": None,
                "duration_ms": None,
                "error": None,
            },
            "start_counter": time.perf_counter(),
        }

        task.add_done_callback(
            lambda completed, current_id=task_id:
                self._on_task_done(current_id, completed)
        )

        return task_id

    def mark_waiting(self, task_id):
        entry = self._tasks.get(task_id)

        if entry and entry["record"]["status"] == "running":
            entry["record"]["status"] = "waiting"
            return True

        return False

    def mark_running(self, task_id):
        entry = self._tasks.get(task_id)

        if entry and entry["record"]["status"] == "waiting":
            entry["record"]["status"] = "running"
            return True

        return False

    def _on_task_done(self, task_id, task):
        entry = self._tasks.get(task_id)

        if entry is None:
            return

        record = entry["record"]

        if record["status"] in ("completed", "failed", "cancelled"):
            return

        record["completed_at"] = self._timestamp()
        record["duration_ms"] = round(
            (time.perf_counter() - entry["start_counter"]) * 1000,
            3,
        )

        if task.cancelled():
            record["status"] = "cancelled"
            return

        exception = task.exception()

        if exception is not None:
            record["status"] = "failed"
            record["error"] = type(exception).__name__
        else:
            record["status"] = "completed"

    def get_task(self, task_id):
        entry = self._tasks.get(task_id)
        return dict(entry["record"]) if entry else None

    def get_all_tasks(self):
        return [
            dict(entry["record"])
            for entry in self._tasks.values()
        ]

    def get_tasks_by_status(self, status):
        return [
            dict(entry["record"])
            for entry in self._tasks.values()
            if entry["record"]["status"] == status
        ]

    def clear(self):
        self._tasks.clear()
