from datetime import UTC

import pytest
from backend.app.profiler.async_profiler.async_analyzer import AsyncAnalyzer


class FakeTracker:
    def __init__(self, records):
        self.records = records

    def get_all_tasks(self):
        return [dict(record) for record in self.records]


@pytest.fixture
def sample_records():
    return [
        {
            "task_id": "1",
            "task_name": "task_one",
            "session_id": "session_a",
            "status": "completed",
            "duration_ms": 120.0,
        },
        {
            "task_id": "2",
            "task_name": "task_two",
            "session_id": "session_a",
            "status": "running",
            "duration_ms": None,
        },
        {
            "task_id": "3",
            "task_name": "task_three",
            "session_id": "session_a",
            "status": "waiting",
            "duration_ms": None,
        },
        {
            "task_id": "4",
            "task_name": "task_four",
            "session_id": "session_b",
            "status": "failed",
            "duration_ms": 1500.0,
        },
        {
            "task_id": "5",
            "task_name": "task_five",
            "session_id": "session_b",
            "status": "cancelled",
            "duration_ms": 50.0,
        },
    ]


def test_report_counts_task_statuses(sample_records):
    analyzer = AsyncAnalyzer(FakeTracker(sample_records))

    report = analyzer.generate_report()

    assert report["total_tasks"] == 5
    assert report["running_tasks"] == 1
    assert report["waiting_tasks"] == 1
    assert report["completed_tasks"] == 1
    assert report["failed_tasks"] == 1
    assert report["cancelled_tasks"] == 1


def test_report_calculates_durations(sample_records):
    analyzer = AsyncAnalyzer(FakeTracker(sample_records))

    report = analyzer.generate_report()

    assert report["average_duration_ms"] == 556.667
    assert report["max_duration_ms"] == 1500.0


def test_report_identifies_slow_tasks(sample_records):
    analyzer = AsyncAnalyzer(
        FakeTracker(sample_records),
        slow_task_threshold_ms=1000,
    )

    report = analyzer.generate_report()

    assert report["slow_task_count"] == 1
    assert report["slow_tasks"][0]["task_name"] == "task_four"


def test_report_filters_by_session(sample_records):
    analyzer = AsyncAnalyzer(FakeTracker(sample_records))

    report = analyzer.generate_report(session_id="session_a")

    assert report["session_id"] == "session_a"
    assert report["total_tasks"] == 3
    assert report["completed_tasks"] == 1
    assert report["failed_tasks"] == 0


def test_empty_report():
    analyzer = AsyncAnalyzer(FakeTracker([]))

    report = analyzer.generate_report()

    assert report["total_tasks"] == 0
    assert report["average_duration_ms"] is None
    assert report["max_duration_ms"] is None
    assert report["slow_task_count"] == 0
    assert report["slow_tasks"] == []


def test_event_loop_metrics_are_included(sample_records):
    analyzer = AsyncAnalyzer(FakeTracker(sample_records))
    metrics = {
        "sample_count": 3,
        "average_delay_ms": 1.2,
        "max_delay_ms": 2.1,
        "delays_ms": [0.8, 1.2, 2.1],
    }

    report = analyzer.generate_report(event_loop_metrics=metrics)

    assert report["event_loop_delay"] == metrics


def test_invalid_slow_task_threshold(sample_records):
    with pytest.raises(ValueError):
        AsyncAnalyzer(FakeTracker(sample_records), slow_task_threshold_ms=-1)

@pytest.mark.parametrize(
    "threshold",
    [float("nan"), float("inf"), float("-inf"), True, "100"],
)
def test_invalid_slow_task_threshold_values(sample_records, threshold):
    with pytest.raises(ValueError):
        AsyncAnalyzer(
            FakeTracker(sample_records),
            slow_task_threshold_ms=threshold,
        )


def test_report_analyzes_task_failures():
    records = [
        {
            "task_id": "1",
            "task_name": "task_one",
            "session_id": "session_a",
            "status": "failed",
            "error": "ValueError",
            "started_at": "2026-12-30T10:00:00+00:00",
            "completed_at": "2026-12-30T10:00:01+00:00",
            "duration_ms": 1000.0,
        },
        {
            "task_id": "2",
            "task_name": "task_two",
            "session_id": "session_a",
            "status": "failed",
            "error": "ValueError",
            "started_at": "2026-12-30T10:01:00+00:00",
            "completed_at": "2026-12-30T10:01:02+00:00",
            "duration_ms": 2000.0,
        },
        {
            "task_id": "3",
            "task_name": "task_three",
            "session_id": "session_a",
            "status": "completed",
            "error": None,
            "duration_ms": 500.0,
        },
        {
            "task_id": "4",
            "task_name": "task_four",
            "session_id": "session_a",
            "status": "failed",
            "error": "RuntimeError",
            "duration_ms": 300.0,
        },
    ]

    analyzer = AsyncAnalyzer(FakeTracker(records))
    report = analyzer.generate_report()

    assert report["failure_count"] == 3
    assert report["failure_rate_percent"] == 75.0
    assert report["failure_types"] == {
        "ValueError": 2,
        "RuntimeError": 1,
    }
    assert len(report["failed_task_details"]) == 3
    assert report["failed_task_details"][0]["task_name"] == "task_one"


def test_failure_analysis_filters_by_session(sample_records):
    analyzer = AsyncAnalyzer(FakeTracker(sample_records))

    report = analyzer.generate_report(session_id="session_b")

    assert report["failure_count"] == 1
    assert report["failure_rate_percent"] == 50.0
    assert report["failure_types"] == {"Unknown": 1}


def test_empty_report_has_zero_failure_rate():
    analyzer = AsyncAnalyzer(FakeTracker([]))

    report = analyzer.generate_report()

    assert report["failure_count"] == 0
    assert report["failure_rate_percent"] == 0.0
    assert report["failure_types"] == {}
    assert report["failed_task_details"] == []


def test_report_detects_completed_task_timeout():
    records = [
        {
            "task_id": "1",
            "task_name": "slow_completed_task",
            "session_id": "session_a",
            "status": "completed",
            "duration_ms": 6000.0,
        },
        {
            "task_id": "2",
            "task_name": "normal_task",
            "session_id": "session_a",
            "status": "completed",
            "duration_ms": 2000.0,
        },
    ]

    analyzer = AsyncAnalyzer(
        FakeTracker(records),
        timeout_threshold_ms=5000,
    )

    report = analyzer.generate_report()

    assert report["timeout_count"] == 1
    assert report["timeout_rate_percent"] == 50.0
    assert report["timed_out_tasks"][0]["task_name"] == "slow_completed_task"
    assert report["timed_out_tasks"][0]["elapsed_ms"] == 6000.0


def test_report_detects_running_task_timeout():
    from datetime import datetime, timedelta

    started_at = (
        datetime.now(UTC) - timedelta(seconds=10)
    ).isoformat()

    records = [
        {
            "task_id": "1",
            "task_name": "long_running_task",
            "session_id": "session_a",
            "status": "running",
            "started_at": started_at,
            "duration_ms": None,
        },
    ]

    analyzer = AsyncAnalyzer(
        FakeTracker(records),
        timeout_threshold_ms=5000,
    )

    report = analyzer.generate_report()

    assert report["timeout_count"] == 1
    assert report["timed_out_tasks"][0]["status"] == "running"
    assert report["timed_out_tasks"][0]["elapsed_ms"] >= 10000


def test_timeout_analysis_excludes_cancelled_tasks():
    records = [
        {
            "task_id": "1",
            "task_name": "cancelled_task",
            "session_id": "session_a",
            "status": "cancelled",
            "duration_ms": 10000.0,
        },
    ]

    analyzer = AsyncAnalyzer(
        FakeTracker(records),
        timeout_threshold_ms=5000,
    )

    report = analyzer.generate_report()

    assert report["timeout_count"] == 0
    assert report["timeout_rate_percent"] == 0.0
    assert report["timed_out_tasks"] == []


def test_timeout_analysis_filters_by_session():
    records = [
        {
            "task_id": "1",
            "task_name": "session_a_task",
            "session_id": "session_a",
            "status": "completed",
            "duration_ms": 7000.0,
        },
        {
            "task_id": "2",
            "task_name": "session_b_task",
            "session_id": "session_b",
            "status": "completed",
            "duration_ms": 8000.0,
        },
    ]

    analyzer = AsyncAnalyzer(
        FakeTracker(records),
        timeout_threshold_ms=5000,
    )

    report = analyzer.generate_report(session_id="session_a")

    assert report["total_tasks"] == 1
    assert report["timeout_count"] == 1
    assert report["timed_out_tasks"][0]["task_name"] == "session_a_task"


@pytest.mark.parametrize(
    "threshold",
    [0, -1, float("nan"), float("inf"), float("-inf"), True, "5000"],
)
def test_invalid_timeout_threshold_values(sample_records, threshold):
    with pytest.raises(ValueError):
        AsyncAnalyzer(
            FakeTracker(sample_records),
            timeout_threshold_ms=threshold,
        )


def test_empty_report_has_zero_timeout_rate():
    analyzer = AsyncAnalyzer(
        FakeTracker([]),
        timeout_threshold_ms=5000,
    )

    report = analyzer.generate_report()

    assert report["timeout_count"] == 0
    assert report["timeout_rate_percent"] == 0.0
    assert report["timed_out_tasks"] == []


def test_report_calculates_minimum_and_total_duration():
    records = [
        {"task_id": "1", "task_name": "one", "status": "completed", "duration_ms": 100.0},
        {"task_id": "2", "task_name": "two", "status": "completed", "duration_ms": 200.0},
        {"task_id": "3", "task_name": "three", "status": "completed", "duration_ms": 300.0},
    ]

    report = AsyncAnalyzer(FakeTracker(records)).generate_report()

    assert report["min_duration_ms"] == 100.0
    assert report["total_duration_ms"] == 600.0


def test_report_calculates_median_duration():
    records = [
        {"task_id": "1", "status": "completed", "duration_ms": 100.0},
        {"task_id": "2", "status": "completed", "duration_ms": 200.0},
        {"task_id": "3", "status": "completed", "duration_ms": 300.0},
    ]

    report = AsyncAnalyzer(FakeTracker(records)).generate_report()

    assert report["median_duration_ms"] == 200.0


def test_report_calculates_percentile_durations():
    records = [
        {
            "task_id": str(index),
            "status": "completed",
            "duration_ms": float(index * 10),
        }
        for index in range(1, 101)
    ]

    report = AsyncAnalyzer(FakeTracker(records)).generate_report()

    assert report["p95_duration_ms"] == 950.0
    assert report["p99_duration_ms"] == 990.0


def test_empty_report_has_empty_performance_statistics():
    report = AsyncAnalyzer(FakeTracker([])).generate_report()

    assert report["min_duration_ms"] is None
    assert report["median_duration_ms"] is None
    assert report["p95_duration_ms"] is None
    assert report["p99_duration_ms"] is None
    assert report["total_duration_ms"] == 0.0

def test_report_classifies_task_performance():
    records = [
        {"task_id": "1", "task_name": "fast_task", "status": "completed", "duration_ms": 50.0},
        {"task_id": "2", "task_name": "normal_task", "status": "completed", "duration_ms": 500.0},
        {"task_id": "3", "task_name": "slow_task", "status": "completed", "duration_ms": 1500.0},
    ]

    report = AsyncAnalyzer(FakeTracker(records)).generate_report()

    assert report["performance_classification_counts"] == {
        "fast": 1,
        "normal": 1,
        "slow": 1,
    }

    classifications = {
        task["task_name"]: task["performance_classification"]
        for task in report["classified_tasks"]
    }

    assert classifications == {
        "fast_task": "fast",
        "normal_task": "normal",
        "slow_task": "slow",
    }


def test_performance_classification_threshold_boundaries():
    records = [
        {"task_id": "1", "task_name": "below_fast", "status": "completed", "duration_ms": 99.9},
        {"task_id": "2", "task_name": "at_fast", "status": "completed", "duration_ms": 100.0},
        {"task_id": "3", "task_name": "below_slow", "status": "completed", "duration_ms": 999.9},
        {"task_id": "4", "task_name": "at_slow", "status": "completed", "duration_ms": 1000.0},
    ]

    report = AsyncAnalyzer(FakeTracker(records)).generate_report()

    classifications = {
        task["task_name"]: task["performance_classification"]
        for task in report["classified_tasks"]
    }

    assert classifications == {
        "below_fast": "fast",
        "at_fast": "normal",
        "below_slow": "normal",
        "at_slow": "slow",
    }


def test_empty_report_has_zero_performance_classifications():
    report = AsyncAnalyzer(FakeTracker([])).generate_report()

    assert report["performance_classification_counts"] == {
        "fast": 0,
        "normal": 0,
        "slow": 0,
    }
    assert report["classified_tasks"] == []


@pytest.mark.parametrize(
    "threshold",
    [-1, float("nan"), float("inf"), float("-inf"), True, "100"],
)
def test_invalid_fast_task_threshold_values(sample_records, threshold):
    with pytest.raises(ValueError):
        AsyncAnalyzer(
            FakeTracker(sample_records),
            fast_task_threshold_ms=threshold,
        )


def test_fast_threshold_must_be_less_than_slow_threshold(sample_records):
    with pytest.raises(ValueError):
        AsyncAnalyzer(
            FakeTracker(sample_records),
            fast_task_threshold_ms=1000,
            slow_task_threshold_ms=1000,
        )

def test_report_calculates_cancellation_rate_and_details():
    records = [
        {
            "task_id": "1",
            "task_name": "completed_task",
            "status": "completed",
            "duration_ms": 100.0,
        },
        {
            "task_id": "2",
            "task_name": "cancelled_task",
            "status": "cancelled",
            "started_at": "2026-12-30T10:00:00+00:00",
            "completed_at": "2026-12-30T10:00:01+00:00",
            "duration_ms": 1000.0,
        },
        {
            "task_id": "3",
            "task_name": "running_task",
            "status": "running",
        },
        {
            "task_id": "4",
            "task_name": "another_cancelled_task",
            "status": "cancelled",
            "duration_ms": 200.0,
        },
    ]

    report = AsyncAnalyzer(FakeTracker(records)).generate_report()

    assert report["cancellation_count"] == 2
    assert report["cancellation_rate_percent"] == 50.0
    assert len(report["cancelled_task_details"]) == 2
    assert report["cancelled_task_details"][0]["task_id"] == "2"
    assert report["cancelled_task_details"][0]["task_name"] == "cancelled_task"


def test_empty_report_has_zero_cancellation_metrics():
    report = AsyncAnalyzer(FakeTracker([])).generate_report()

    assert report["cancellation_count"] == 0
    assert report["cancellation_rate_percent"] == 0.0
    assert report["cancelled_task_details"] == []


def test_cancellation_rate_is_zero_without_cancelled_tasks():
    records = [
        {"task_id": "1", "status": "completed", "duration_ms": 100.0},
        {"task_id": "2", "status": "running"},
    ]

    report = AsyncAnalyzer(FakeTracker(records)).generate_report()

    assert report["cancellation_count"] == 0
    assert report["cancellation_rate_percent"] == 0.0
    assert report["cancelled_task_details"] == []

def test_report_calculates_retry_metrics_and_details():
    records = [
        {
            "task_id": "1",
            "task_name": "task_one",
            "retry_count": 2,
            "retry_history": [
                {"attempt": 1, "timestamp": "2026-12-30T10:00:00+00:00", "reason": "Network error"},
                {"attempt": 2, "timestamp": "2026-12-30T10:01:00+00:00", "reason": "Timeout"},
            ],
        },
        {
            "task_id": "2",
            "task_name": "task_two",
            "retry_count": 1,
            "retry_history": [
                {"attempt": 1, "timestamp": "2026-12-30T10:02:00+00:00", "reason": "Temporary error"},
            ],
        },
        {
            "task_id": "3",
            "task_name": "task_three",
            "retry_count": 0,
            "retry_history": [],
        },
        {
            "task_id": "4",
            "task_name": "task_four",
        },
    ]

    report = AsyncAnalyzer(FakeTracker(records)).generate_report()

    assert report["total_retry_count"] == 3
    assert report["retried_task_count"] == 2
    assert report["retry_rate_percent"] == 50.0
    assert len(report["retried_task_details"]) == 2
    assert report["retried_task_details"][0]["task_name"] == "task_one"
    assert report["retried_task_details"][0]["retry_count"] == 2
    assert len(report["retried_task_details"][0]["retry_history"]) == 2


def test_empty_report_has_zero_retry_metrics():
    report = AsyncAnalyzer(FakeTracker([])).generate_report()

    assert report["total_retry_count"] == 0
    assert report["retried_task_count"] == 0
    assert report["retry_rate_percent"] == 0.0
    assert report["retried_task_details"] == []


def test_retry_rate_is_zero_without_retried_tasks():
    records = [
        {"task_id": "1", "task_name": "task_one", "retry_count": 0},
        {"task_id": "2", "task_name": "task_two"},
    ]

    report = AsyncAnalyzer(FakeTracker(records)).generate_report()

    assert report["total_retry_count"] == 0
    assert report["retried_task_count"] == 0
    assert report["retry_rate_percent"] == 0.0
    assert report["retried_task_details"] == []

def test_report_calculates_dependency_metrics_and_details():
    records = [
        {
            "task_id": "1",
            "task_name": "task_one",
            "dependency_ids": ["2", "3"],
        },
        {
            "task_id": "2",
            "task_name": "task_two",
            "dependency_ids": ["3"],
        },
        {
            "task_id": "3",
            "task_name": "task_three",
            "dependency_ids": [],
        },
        {
            "task_id": "4",
            "task_name": "task_four",
        },
    ]

    report = AsyncAnalyzer(FakeTracker(records)).generate_report()

    assert report["total_dependency_count"] == 3
    assert report["tasks_with_dependencies"] == 2
    assert report["dependency_rate_percent"] == 50.0
    assert len(report["dependency_details"]) == 2
    assert report["dependency_details"][0]["task_id"] == "1"
    assert report["dependency_details"][0]["dependency_count"] == 2
    assert report["dependency_details"][0]["dependency_ids"] == ["2", "3"]


def test_empty_report_has_zero_dependency_metrics():
    report = AsyncAnalyzer(FakeTracker([])).generate_report()

    assert report["total_dependency_count"] == 0
    assert report["tasks_with_dependencies"] == 0
    assert report["dependency_rate_percent"] == 0.0
    assert report["dependency_details"] == []


def test_dependency_metrics_are_zero_without_dependencies():
    records = [
        {"task_id": "1", "task_name": "task_one", "dependency_ids": []},
        {"task_id": "2", "task_name": "task_two"},
    ]

    report = AsyncAnalyzer(FakeTracker(records)).generate_report()

    assert report["total_dependency_count"] == 0
    assert report["tasks_with_dependencies"] == 0
    assert report["dependency_rate_percent"] == 0.0
    assert report["dependency_details"] == []

def test_dependency_readiness_classifies_all_statuses():
    records = [
        {"task_id": "1", "task_name": "completed", "status": "completed"},
        {"task_id": "2", "task_name": "running", "status": "running"},
        {"task_id": "3", "task_name": "failed", "status": "failed"},
        {"task_id": "4", "task_name": "cancelled", "status": "cancelled"},
        {"task_id": "5", "task_name": "ready_task", "status": "waiting",
         "dependency_ids": ["1"]},
        {"task_id": "6", "task_name": "waiting_task", "status": "waiting",
         "dependency_ids": ["2"]},
        {"task_id": "7", "task_name": "blocked_task", "status": "waiting",
         "dependency_ids": ["3"]},
        {"task_id": "8", "task_name": "cancelled_dependency_task",
         "status": "waiting", "dependency_ids": ["4"]},
        {"task_id": "9", "task_name": "missing_task", "status": "waiting",
         "dependency_ids": ["unknown"]},
    ]

    report = AsyncAnalyzer(FakeTracker(records)).generate_report()

    assert report["dependency_readiness_counts"] == {
        "ready": 1, "waiting": 1, "blocked": 2, "missing": 1,
    }

    details = {
        item["task_name"]: item["readiness_status"]
        for item in report["dependency_readiness_details"]
    }

    assert details["ready_task"] == "ready"
    assert details["waiting_task"] == "waiting"
    assert details["blocked_task"] == "blocked"
    assert details["cancelled_dependency_task"] == "blocked"
    assert details["missing_task"] == "missing"


def test_dependency_readiness_empty_report():
    report = AsyncAnalyzer(FakeTracker([])).generate_report()

    assert report["dependency_readiness_counts"] == {
        "ready": 0, "waiting": 0, "blocked": 0, "missing": 0,
    }
    assert report["dependency_readiness_details"] == []


def test_dependency_readiness_handles_malformed_dependency_ids():
    records = [
        {
            "task_id": "1",
            "task_name": "malformed_task",
            "dependency_ids": "invalid",
        },
        {
            "task_id": "2",
            "task_name": "valid_task",
            "dependency_ids": ["unknown", "", None],
        },
    ]

    report = AsyncAnalyzer(FakeTracker(records)).generate_report()

    assert report["dependency_readiness_counts"]["missing"] == 1
    assert report["dependency_readiness_details"][0]["dependency_ids"] == [
        "unknown"
    ]

