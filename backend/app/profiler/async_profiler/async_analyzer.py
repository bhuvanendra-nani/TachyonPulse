"""Analyze asyncio task records and generate performance reports."""

import math
from collections import Counter
from datetime import UTC, datetime
from statistics import median


class AsyncAnalyzer:
    """Summarize task lifecycle, execution duration, and failures."""

    def __init__(
        self,
        tracker,
        slow_task_threshold_ms=1000,
        timeout_threshold_ms=5000,
        fast_task_threshold_ms=100,
    ):
        if (
            not isinstance(slow_task_threshold_ms, (int, float))
            or isinstance(slow_task_threshold_ms, bool)
            or not math.isfinite(slow_task_threshold_ms)
            or slow_task_threshold_ms < 0
        ):
            raise ValueError(
                "slow_task_threshold_ms must be a finite non-negative number"
            )

        if (
            not isinstance(timeout_threshold_ms, (int, float))
            or isinstance(timeout_threshold_ms, bool)
            or not math.isfinite(timeout_threshold_ms)
            or timeout_threshold_ms <= 0
        ):
            raise ValueError(
                "timeout_threshold_ms must be a finite positive number"
            )

        if (
            not isinstance(fast_task_threshold_ms, (int, float))
            or isinstance(fast_task_threshold_ms, bool)
            or not math.isfinite(fast_task_threshold_ms)
            or fast_task_threshold_ms < 0
        ):
            raise ValueError(
                "fast_task_threshold_ms must be a finite non-negative number"
            )

        if (
            slow_task_threshold_ms > 0
            and fast_task_threshold_ms >= slow_task_threshold_ms
        ):
            raise ValueError(
                "fast_task_threshold_ms must be less than slow_task_threshold_ms"
            )

        self.tracker = tracker
        self.fast_task_threshold_ms = fast_task_threshold_ms
        self.slow_task_threshold_ms = slow_task_threshold_ms
        self.timeout_threshold_ms = timeout_threshold_ms

    @staticmethod
    def _elapsed_time_ms(record, current_time):
        """Return a task's elapsed time when it can be determined."""
        duration = record.get("duration_ms")

        if (
            isinstance(duration, (int, float))
            and not isinstance(duration, bool)
            and math.isfinite(duration)
            and duration >= 0
        ):
            return duration

        started_at = record.get("started_at")

        if not isinstance(started_at, str):
            return None

        try:
            start_time = datetime.fromisoformat(
                started_at.replace("Z", "+00:00")  # noqa: FURB162
            )

            if start_time.tzinfo is None:
                start_time = start_time.replace(tzinfo=UTC)

            elapsed = (current_time - start_time).total_seconds() * 1000

            if elapsed < 0 or not math.isfinite(elapsed):
                return None

            return elapsed
        except (ValueError, TypeError, OverflowError):
            return None

    def generate_report(self, session_id=None, event_loop_metrics=None):
        """Generate a performance, failure, and timeout report."""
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
            "cancellation_count": 0,
            "cancellation_rate_percent": 0.0,
            "cancelled_task_details": [],
            "total_retry_count": 0,
            "retried_task_count": 0,
            "retry_rate_percent": 0.0,
            "retried_task_details": [],
            "total_dependency_count": 0,
            "tasks_with_dependencies": 0,
            "dependency_rate_percent": 0.0,
            "dependency_details": [],
            "dependency_readiness_counts": {
                "ready": 0,
                "waiting": 0,
                "blocked": 0,
                "missing": 0,
            },
            "dependency_readiness_details": [],
            "average_duration_ms": None,
            "min_duration_ms": None,
            "median_duration_ms": None,
            "p95_duration_ms": None,
            "p99_duration_ms": None,
            "total_duration_ms": 0.0,
            "max_duration_ms": None,
            "slow_task_count": 0,
            "slow_tasks": [],
            "performance_classification_counts": {
                "fast": 0,
                "normal": 0,
                "slow": 0,
            },
            "classified_tasks": [],
            "failure_count": 0,
            "failure_rate_percent": 0.0,
            "failure_types": {},
            "failed_task_details": [],
            "timeout_threshold_ms": self.timeout_threshold_ms,
            "timeout_count": 0,
            "timeout_rate_percent": 0.0,
            "timed_out_tasks": [],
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
            sorted_durations = sorted(durations)
            report["average_duration_ms"] = round(
                sum(durations) / len(durations), 3
            )
            report["min_duration_ms"] = round(min(durations), 3)
            report["median_duration_ms"] = round(median(durations), 3)
            report["p95_duration_ms"] = round(
                sorted_durations[math.ceil(0.95 * len(sorted_durations)) - 1], 3
            )
            report["p99_duration_ms"] = round(
                sorted_durations[math.ceil(0.99 * len(sorted_durations)) - 1], 3
            )
            report["total_duration_ms"] = round(sum(durations), 3)
            report["max_duration_ms"] = round(max(durations), 3)

        slow_tasks = [
            dict(record) for record in measured_records
            if record["duration_ms"] >= self.slow_task_threshold_ms
        ]

        report["slow_tasks"] = slow_tasks
        report["slow_task_count"] = len(slow_tasks)

        classified_tasks = []
        classification_counts = {
            "fast": 0,
            "normal": 0,
            "slow": 0,
        }

        for record in measured_records:
            duration = record["duration_ms"]

            if duration >= self.slow_task_threshold_ms:
                classification = "slow"
            elif duration < self.fast_task_threshold_ms:
                classification = "fast"
            else:
                classification = "normal"

            task_details = dict(record)
            task_details["performance_classification"] = classification
            classified_tasks.append(task_details)
            classification_counts[classification] += 1

        report["classified_tasks"] = classified_tasks
        report["performance_classification_counts"] = classification_counts

        cancelled_records = [
            record for record in records
            if record.get("status") == "cancelled"
        ]

        report["cancellation_count"] = len(cancelled_records)

        if records:
            report["cancellation_rate_percent"] = round(
                len(cancelled_records) / len(records) * 100,
                2,
            )

        report["cancelled_task_details"] = [
            {
                "task_id": record.get("task_id"),
                "task_name": record.get("task_name"),
                "started_at": record.get("started_at"),
                "completed_at": record.get("completed_at"),
                "duration_ms": record.get("duration_ms"),
            }
            for record in cancelled_records
        ]

        retried_records = []
        total_retry_count = 0

        for record in records:
            retry_count = record.get("retry_count", 0)

            if (
                isinstance(retry_count, int)
                and not isinstance(retry_count, bool)
                and retry_count > 0
            ):
                retried_records.append(record)
                total_retry_count += retry_count

        report["total_retry_count"] = total_retry_count
        report["retried_task_count"] = len(retried_records)

        if records:
            report["retry_rate_percent"] = round(
                len(retried_records) / len(records) * 100,
                2,
            )

        report["retried_task_details"] = [
            {
                "task_id": record.get("task_id"),
                "task_name": record.get("task_name"),
                "retry_count": record.get("retry_count"),
                "retry_history": [
                    dict(item)
                    for item in record.get("retry_history", [])
                    if isinstance(item, dict)
                ],
            }
            for record in retried_records
        ]

        dependency_records = []
        total_dependency_count = 0

        for record in records:
            dependency_ids = record.get("dependency_ids", [])

            if not isinstance(dependency_ids, list):
                continue

            valid_dependency_ids = [
                dependency_id for dependency_id in dependency_ids
                if isinstance(dependency_id, str) and dependency_id
            ]

            if valid_dependency_ids:
                dependency_records.append(
                    (record, valid_dependency_ids)
                )
                total_dependency_count += len(valid_dependency_ids)

        report["total_dependency_count"] = total_dependency_count
        report["tasks_with_dependencies"] = len(dependency_records)

        if records:
            report["dependency_rate_percent"] = round(
                len(dependency_records) / len(records) * 100,
                2,
            )

        report["dependency_details"] = [
            {
                "task_id": record.get("task_id"),
                "task_name": record.get("task_name"),
                "dependency_ids": list(dependency_ids),
                "dependency_count": len(dependency_ids),
            }
            for record, dependency_ids in dependency_records
        ]

        # Analyze whether each task's dependencies are ready.
        task_lookup = {
            record.get("task_id"): record
            for record in records
            if isinstance(record.get("task_id"), str)
            and record.get("task_id")
        }

        readiness_counts = {
            "ready": 0,
            "waiting": 0,
            "blocked": 0,
            "missing": 0,
        }
        readiness_details = []

        for record, dependency_ids in dependency_records:
            dependency_statuses = []

            for dependency_id in dependency_ids:
                dependency = task_lookup.get(dependency_id)
                dependency_statuses.append({
                    "task_id": dependency_id,
                    "status": (
                        dependency.get("status")
                        if dependency is not None
                        else "missing"
                    ),
                })

            statuses_found = [
                item["status"] for item in dependency_statuses
            ]

            if "missing" in statuses_found:
                readiness = "missing"
            elif any(
                status in ("failed", "cancelled")
                for status in statuses_found
            ):
                readiness = "blocked"
            elif all(
                status == "completed" for status in statuses_found
            ):
                readiness = "ready"
            else:
                readiness = "waiting"

            readiness_counts[readiness] += 1
            readiness_details.append({
                "task_id": record.get("task_id"),
                "task_name": record.get("task_name"),
                "dependency_ids": list(dependency_ids),
                "dependency_statuses": dependency_statuses,
                "readiness_status": readiness,
            })

        report["dependency_readiness_counts"] = readiness_counts
        report["dependency_readiness_details"] = readiness_details

        failed_records = [
            record for record in records
            if record.get("status") == "failed"
        ]

        failure_types = Counter(
            record.get("error") or "Unknown"
            for record in failed_records
        )

        report["failure_count"] = len(failed_records)

        if records:
            report["failure_rate_percent"] = round(
                len(failed_records) / len(records) * 100,
                2,
            )

        report["failure_types"] = dict(failure_types)

        report["failed_task_details"] = [
            {
                "task_id": record.get("task_id"),
                "task_name": record.get("task_name"),
                "error": record.get("error") or "Unknown",
                "started_at": record.get("started_at"),
                "completed_at": record.get("completed_at"),
                "duration_ms": record.get("duration_ms"),
            }
            for record in failed_records
        ]

        current_time = datetime.now(UTC)
        timed_out_tasks = []

        for record in records:
            if record.get("status") == "cancelled":
                continue

            elapsed_ms = self._elapsed_time_ms(record, current_time)

            if (
                elapsed_ms is not None
                and elapsed_ms >= self.timeout_threshold_ms
            ):
                timed_out_tasks.append({
                    "task_id": record.get("task_id"),
                    "task_name": record.get("task_name"),
                    "status": record.get("status"),
                    "elapsed_ms": round(elapsed_ms, 3),
                    "timeout_threshold_ms": self.timeout_threshold_ms,
                })

        report["timeout_count"] = len(timed_out_tasks)

        eligible_tasks = sum(
            1 for record in records
            if record.get("status") != "cancelled"
        )

        if eligible_tasks:
            report["timeout_rate_percent"] = round(
                len(timed_out_tasks) / eligible_tasks * 100,
                2,
            )

        report["timed_out_tasks"] = timed_out_tasks

        return report
