import asyncio
import time
import uuid
from datetime import UTC, datetime


class TaskTracker:
    """Maintain task information and lifecycle history."""

    def __init__(self):
        self._tasks = {}
        self._task_ids_by_task = {}

    @staticmethod
    def _timestamp():
        return datetime.now(UTC).isoformat()

    @staticmethod
    def _copy_record(record):
        copied = dict(record)
        copied["status_history"] = [
            dict(item) for item in record["status_history"]
        ]
        copied["retry_history"] = [
            dict(item) for item in record["retry_history"]
        ]
        copied["dependency_ids"] = list(record["dependency_ids"])
        return copied

    def _update_status(self, record, status):
        if record["status"] == status:
            return

        record["status"] = status
        record["status_history"].append({
            "status": status,
            "timestamp": self._timestamp(),
        })

    def register_task(self, task, session_id=None):
        if not isinstance(task, asyncio.Task):
            raise TypeError("task must be an asyncio.Task")

        existing_task_id = self._task_ids_by_task.get(task)

        if existing_task_id is not None:
            existing_record = self._tasks[existing_task_id]["record"]
            existing_session_id = existing_record["session_id"]

            if session_id is not None:
                if (
                    existing_session_id is not None
                    and existing_session_id != session_id
                ):
                    raise ValueError(
                        "task is already registered to a different session"
                    )

                if existing_session_id is None:
                    existing_record["session_id"] = session_id

            return existing_task_id

        task_id = str(uuid.uuid4())
        self._task_ids_by_task[task] = task_id

        started_at = self._timestamp()

        self._tasks[task_id] = {
            "record": {
                "task_id": task_id,
                "task_name": task.get_name(),
                "session_id": session_id,
                "status": "running",
                "started_at": started_at,
                "completed_at": None,
                "duration_ms": None,
                "error": None,
                "retry_count": 0,
                "retry_history": [],
                "dependency_ids": [],
                "status_history": [
                    {
                        "status": "running",
                        "timestamp": started_at,
                    }
                ],
            },
            "start_counter": time.perf_counter(),
        }

        task.add_done_callback(
            lambda completed, current_id=task_id:
                self._on_task_done(current_id, completed)
        )

        return task_id

    def record_retry(self, task_id, reason=None):
        """Record a retry attempt for an active task."""
        entry = self._tasks.get(task_id)

        if entry is None:
            return False

        record = entry["record"]

        if record["status"] not in ("running", "waiting"):
            return False

        record["retry_count"] += 1
        record["retry_history"].append({
            "attempt": record["retry_count"],
            "timestamp": self._timestamp(),
            "reason": reason,
        })

        return True

    def add_dependency(self, task_id, depends_on_task_id):
        """Add a dependency while preventing invalid and circular links."""
        if (
            task_id == depends_on_task_id
            or task_id not in self._tasks
            or depends_on_task_id not in self._tasks
        ):
            return False

        dependencies = self._tasks[task_id]["record"]["dependency_ids"]

        if depends_on_task_id in dependencies:
            return False

        # Check whether the new relationship would create a cycle.
        pending = [depends_on_task_id]
        visited = set()

        while pending:
            current_id = pending.pop()

            if current_id == task_id:
                return False

            if current_id in visited:
                continue

            visited.add(current_id)
            current_entry = self._tasks.get(current_id)

            if current_entry is not None:
                pending.extend(
                    current_entry["record"]["dependency_ids"]
                )

        dependencies.append(depends_on_task_id)
        return True

    def mark_waiting(self, task_id):
        entry = self._tasks.get(task_id)

        if entry and entry["record"]["status"] == "running":
            self._update_status(entry["record"], "waiting")
            return True

        return False

    def mark_running(self, task_id):
        entry = self._tasks.get(task_id)

        if entry and entry["record"]["status"] == "waiting":
            self._update_status(entry["record"], "running")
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
            self._update_status(record, "cancelled")
            return

        exception = task.exception()

        if exception is not None:
            record["error"] = type(exception).__name__
            self._update_status(record, "failed")
        else:
            self._update_status(record, "completed")

    def get_task(self, task_id):
        entry = self._tasks.get(task_id)
        return self._copy_record(entry["record"]) if entry else None

    def get_all_tasks(self):
        return [
            self._copy_record(entry["record"])
            for entry in self._tasks.values()
        ]

    def get_tasks_by_status(self, status):
        return [
            self._copy_record(entry["record"])
            for entry in self._tasks.values()
            if entry["record"]["status"] == status
        ]

    def clear(self):
        self._tasks.clear()
        self._task_ids_by_task.clear()
