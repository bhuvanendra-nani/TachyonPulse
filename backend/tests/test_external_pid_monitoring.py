"""End-to-end integration tests for profiling external Python processes by PID."""

import json
import subprocess
import sys
import time
from pathlib import Path

import pytest

BACKEND_DIR = Path(__file__).resolve().parent.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.monitoring import ResourceCollector
from app.schemas.profiling_result import ProfilingResultCreate

_WORKER_SCRIPT = """
import threading
import time

started = threading.Event()
ready_count = 0
lock = threading.Lock()


def worker():
    global ready_count
    with lock:
        ready_count += 1
        if ready_count >= 2:
            started.set()
    while True:
        _ = sum(i * i for i in range(1000))
        time.sleep(0.02)


for idx in range(2):
    t = threading.Thread(target=worker, name=f"worker-{idx}", daemon=True)
    t.start()

started.wait(timeout=5.0)
print("READY", flush=True)

while True:
    time.sleep(0.1)
"""


def _terminate_process(proc: subprocess.Popen[str]) -> None:
    """Terminate a spawned subprocess cleanly with kill fallback."""
    if proc.poll() is not None:
        return
    proc.terminate()
    try:
        proc.wait(timeout=5)
    except subprocess.TimeoutExpired:
        proc.kill()
        proc.wait(timeout=5)


def test_live_external_python_subprocess_profiling() -> None:
    proc = subprocess.Popen(
        [sys.executable, "-c", _WORKER_SCRIPT],
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
    )
    try:
        assert proc.stdout is not None
        ready_line = proc.stdout.readline().strip()
        assert ready_line == "READY", f"Subprocess failed to signal READY (got {ready_line!r})"

        collector = ResourceCollector()
        session_id = 201
        collector.start_profiling(session_id, {"pid": proc.pid})
        time.sleep(0.2)
        collector.stop_profiling(session_id)
        result = collector.get_results(session_id)

        assert result["session_id"] == 201
        assert type(result["session_id"]) is int
        assert result["profiler_type"] == "thread_resource"
        assert result["status"] == "completed"
        assert result["duration_ms"] > 0

        json.dumps(result)
        validated = ProfilingResultCreate(**result)
        assert validated.session_id == 201
        assert validated.profiler_type == "thread_resource"
        assert validated.status == "completed"

        threads = result["metrics"]["threads"]
        assert threads["total_threads"] >= 2
        assert threads["active_thread_count"] >= 2
        for thread_item in threads["threads"]:
            assert thread_item["name"].startswith("os-thread-")
            assert thread_item["thread_id"] == thread_item["native_id"]

        memory = result["metrics"]["memory"]
        assert memory["rss_bytes"] > 0
        assert memory["vms_bytes"] > 0

        cpu = result["metrics"]["cpu"]
        assert 0.0 <= cpu["process_cpu_percent"] <= 100.0
    finally:
        _terminate_process(proc)


def test_dead_pid_returns_failed_result_without_unhandled_exception() -> None:
    proc = subprocess.Popen([sys.executable, "-c", "pass"])
    dead_pid = proc.pid
    proc.wait(timeout=5)

    collector = ResourceCollector()
    session_id = 202
    collector.start_profiling(session_id, {"pid": dead_pid})
    collector.stop_profiling(session_id)
    result = collector.get_results(session_id)

    assert isinstance(result, dict)
    assert result["session_id"] == 202
    assert result["profiler_type"] == "thread_resource"
    assert result["status"] == "failed"
    assert "duration_ms" in result
    assert "metrics" in result
    json.dumps(result)


@pytest.mark.parametrize("bad_pid", [True, 0, -10, "1234"])
def test_invalid_pid_config_raises_value_error(bad_pid: object) -> None:
    collector = ResourceCollector()
    with pytest.raises(ValueError):
        collector.start_profiling(203, {"pid": bad_pid})
