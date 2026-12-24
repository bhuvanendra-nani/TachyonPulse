"""Analyze asyncio task records and generate performance reports."""

import math


class AsyncAnalyzer:
    """Summarize task lifecycle, execution duration, and slow tasks."""

    def __init__(self, tracker, slow_task_threshold_ms=1000):
        if (
            not isinstance(slow_task_threshold_ms, (int, float))
            or isinstance(slow_task_threshold_ms, bool)
            or not math.isfinite(slow_task_threshold_ms)
            or slow_task_threshold_ms < 0
        ):
            raise ValueError(
                "slow_task_threshold_ms must be a finite non-negative number"
            )

        self.tracker = tracker
        self.slow_task_threshold_ms = slow_task_threshold_ms

    def generate_report(self, session_id=None, event_loop_metrics=None):
        """Generate a performance report from tracked task records."""
        if session_id is not None and type(session_id) is not int:
            raise TypeError("session_id must be an integer or None")

        records = self.tracker.get_all_tasks()

        if session_id is not None:
            records = [
                record for record in records
                if record.get("session_id") == session_id
            ]

        statuses = ("running", "waiting", "completed", "failed", "cancelled")

        report = {
            "session_id": session_id,
            "total_tasks": len(records),
            "running_tasks": 0,
            "waiting_tasks": 0,
            "completed_tasks": 0,
            "failed_tasks": 0,
            "cancelled_tasks": 0,
            "average_duration_ms": None,
            "max_duration_ms": None,
            "slow_task_count": 0,
            "slow_tasks": [],
            "event_loop_delay": event_loop_metrics,
        }

        for status in statuses:
            report[f"{status}_tasks"] = sum(
                1 for record in records
                if record.get("status") == status
            )

        measured_records = [
            record for record in records
            if isinstance(record.get("duration_ms"), (int, float))
            and not isinstance(record.get("duration_ms"), bool)
            and math.isfinite(record["duration_ms"])
            and record["duration_ms"] >= 0
        ]

        durations = [record["duration_ms"] for record in measured_records]

        if durations:
            report["average_duration_ms"] = round(
                sum(durations) / len(durations), 3
            )
            report["max_duration_ms"] = round(max(durations), 3)

        slow_tasks = [
            dict(record) for record in measured_records
            if record["duration_ms"] >= self.slow_task_threshold_ms
        ]

        report["slow_tasks"] = slow_tasks
        report["slow_task_count"] = len(slow_tasks)

        return report
