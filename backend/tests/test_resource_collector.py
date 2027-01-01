"""Multi-threaded workload and contract tests for ResourceCollector."""

import concurrent.futures
import json
import sys
import time
from pathlib import Path

import pytest

BACKEND_DIR = Path(__file__).resolve().parent.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.monitoring import (
    PROFILER_TYPE,
    ResourceCollector,
    get_results,
    start_profiling,
    stop_profiling,
)
from app.monitoring import resource_collector as rc_module


def _cpu_bound_task(iterations: int) -> int:
    total = 0
    for i in range(iterations):
        total += i * i
    return total


def test_module_interface_under_thread_pool_workload() -> None:
    session_id = "test-thread-pool-session"
    start_profiling(session_id, config={"workers": 4})

    with concurrent.futures.ThreadPoolExecutor(max_workers=4) as executor:
        futures = [executor.submit(_cpu_bound_task, 50_000) for _ in range(4)]
        results = [future.result() for future in futures]

    assert len(results) == 4
    stop_profiling(session_id)

    payload = get_results(session_id)
    serialized = json.dumps(payload)
    round_tripped = json.loads(serialized)

    assert set(round_tripped.keys()) == {
        "session_id",
        "profiler_type",
        "status",
        "duration_ms",
        "metrics",
    }
    assert round_tripped["session_id"] == session_id
    assert round_tripped["profiler_type"] == PROFILER_TYPE == "thread_resource"
    assert round_tripped["status"] == "completed"
    assert isinstance(round_tripped["duration_ms"], float)
    assert round_tripped["duration_ms"] > 0.0
    assert round_tripped["duration_ms"] == round(round_tripped["duration_ms"], 2)

    metrics = round_tripped["metrics"]
    assert set(metrics.keys()) == {"timestamp", "threads", "cpu", "memory"}
    assert isinstance(metrics["timestamp"], float)

    threads = metrics["threads"]
    assert set(threads.keys()) == {"active_thread_count", "total_threads", "threads"}
    assert threads["active_thread_count"] >= 1
    assert len(threads["threads"]) == threads["total_threads"]

    cpu = metrics["cpu"]
    assert set(cpu.keys()) == {"process_cpu_percent", "raw_cpu_percent"}
    assert 0.0 <= cpu["process_cpu_percent"] <= 100.0
    assert cpu["raw_cpu_percent"] >= 0.0

    memory = metrics["memory"]
    assert set(memory.keys()) == {"rss_bytes", "vms_bytes", "memory_percent"}
    assert memory["rss_bytes"] > 0
    assert memory["vms_bytes"] > 0
    assert memory["memory_percent"] >= 0.0


def test_resource_collector_module_exports_share_default_instance() -> None:
    session_id = "shared-default-instance-session"
    rc_module.start_profiling(session_id)
    time.sleep(0.01)
    stop_profiling(session_id)

    result = get_results(session_id)
    assert result["session_id"] == session_id
    assert result["status"] == "completed"
    assert result["duration_ms"] > 0.0


def test_unknown_session_returns_failed_status_without_crashing() -> None:
    collector = ResourceCollector()
    result = collector.get_results("does-not-exist")

    assert result["session_id"] == "does-not-exist"
    assert result["profiler_type"] == "thread_resource"
    assert result["status"] == "failed"
    assert result["duration_ms"] == 0.0
    json.dumps(result)


def test_stop_unknown_session_marks_failed() -> None:
    collector = ResourceCollector()
    collector.stop_profiling("unknown-stop-session")

    assert collector.get_session_status("unknown-stop-session") == "failed"
    result = collector.get_results("unknown-stop-session")
    assert result["status"] == "failed"
    assert result["profiler_type"] == "thread_resource"
    json.dumps(result)


def test_double_stop_preserves_completed_result() -> None:
    collector = ResourceCollector()
    session_id = "double-stop-session"

    collector.start_profiling(session_id)
    assert collector.get_session_status(session_id) == "running"
    time.sleep(0.01)
    collector.stop_profiling(session_id)
    first_result = collector.get_results(session_id)
    assert first_result["status"] == "completed"
    assert collector.get_session_status(session_id) == "completed"

    collector.stop_profiling(session_id)
    second_result = collector.get_results(session_id)
    assert second_result["status"] == "completed"
    assert second_result["duration_ms"] == first_result["duration_ms"]
    assert second_result["metrics"]["timestamp"] == first_result["metrics"]["timestamp"]


def test_int_session_id_matches_pydantic_profiling_result_create_schema() -> None:
    from app.schemas.profiling_result import ProfilingResultCreate

    session_id = 101
    start_profiling(session_id, {})
    time.sleep(0.01)
    stop_profiling(session_id)

    result = get_results(session_id)
    assert type(result["session_id"]) is int
    assert result["session_id"] == 101
    assert result["profiler_type"] == "thread_resource"
    assert result["status"] == "completed"

    validated = ProfilingResultCreate(**result)
    assert validated.session_id == 101
    assert validated.profiler_type == "thread_resource"
    assert validated.status == "completed"
    assert validated.duration_ms >= 0


@pytest.mark.parametrize("bad_session_id", [True, False, None])
def test_invalid_session_id_type_raises_type_error(bad_session_id: object) -> None:
    collector = ResourceCollector()
    with pytest.raises(TypeError):
        collector.start_profiling(bad_session_id)  # type: ignore[arg-type]


@pytest.mark.parametrize("bad_session_id", ["", "   "])
def test_empty_session_id_raises_value_error(bad_session_id: str) -> None:
    collector = ResourceCollector()
    with pytest.raises(ValueError):
        collector.start_profiling(bad_session_id)
    with pytest.raises(ValueError):
        collector.stop_profiling(bad_session_id)  # type: ignore[arg-type]
    with pytest.raises(ValueError):
        collector.get_results(bad_session_id)  # type: ignore[arg-type]
