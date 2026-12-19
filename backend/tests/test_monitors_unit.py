"""Unit tests for ThreadMonitor, CPUMonitor, and MemoryMonitor."""

import json
import sys
import threading
import time
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parent.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.monitoring.cpu_monitor import CPUMonitor
from app.monitoring.memory_monitor import MemoryMonitor
from app.monitoring.thread_monitor import ThreadMonitor


def test_thread_monitor_snapshot_schema_and_types() -> None:
    monitor = ThreadMonitor()
    snapshot = monitor.collect()

    assert set(snapshot.keys()) == {"active_thread_count", "total_threads", "threads"}
    assert isinstance(snapshot["active_thread_count"], int)
    assert isinstance(snapshot["total_threads"], int)
    assert snapshot["active_thread_count"] >= 1
    assert snapshot["total_threads"] >= 1
    assert isinstance(snapshot["threads"], list)
    assert len(snapshot["threads"]) == snapshot["total_threads"]

    expected_thread_keys = {"thread_id", "native_id", "name", "is_alive", "is_daemon"}
    for entry in snapshot["threads"]:
        assert set(entry.keys()) == expected_thread_keys
        assert entry["thread_id"] is None or isinstance(entry["thread_id"], int)
        assert entry["native_id"] is None or isinstance(entry["native_id"], int)
        assert isinstance(entry["name"], str)
        assert isinstance(entry["is_alive"], bool)
        assert isinstance(entry["is_daemon"], bool)
        # Ensure process-level CPU/memory metrics are not mixed into thread entries.
        assert "cpu" not in entry
        assert "process_cpu_percent" not in entry
        assert "raw_cpu_percent" not in entry
        assert "memory" not in entry
        assert "rss_bytes" not in entry
        assert "vms_bytes" not in entry
        assert "memory_percent" not in entry

    json.dumps(snapshot)


def test_thread_monitor_detects_active_worker_thread() -> None:
    started = threading.Event()
    release = threading.Event()

    def worker() -> None:
        started.set()
        release.wait(timeout=5.0)

    thread = threading.Thread(target=worker, name="test-monitor-worker", daemon=True)
    thread.start()
    try:
        assert started.wait(timeout=2.0)
        snapshot = ThreadMonitor().collect()
        names = [entry["name"] for entry in snapshot["threads"]]
        assert "test-monitor-worker" in names
        assert snapshot["active_thread_count"] >= 2
        worker_entry = next(
            entry for entry in snapshot["threads"] if entry["name"] == "test-monitor-worker"
        )
        assert worker_entry["is_alive"] is True
        assert worker_entry["is_daemon"] is True
    finally:
        release.set()
        thread.join(timeout=2.0)


def test_cpu_monitor_normalized_and_raw_values() -> None:
    monitor = CPUMonitor()
    monitor.start()
    end = time.perf_counter() + 0.05
    total = 0
    while time.perf_counter() < end:
        total += 1
    assert total > 0

    snapshot = monitor.collect()
    assert set(snapshot.keys()) == {"process_cpu_percent", "raw_cpu_percent"}
    assert isinstance(snapshot["process_cpu_percent"], float)
    assert isinstance(snapshot["raw_cpu_percent"], float)
    assert 0.0 <= snapshot["process_cpu_percent"] <= 100.0
    assert snapshot["raw_cpu_percent"] >= 0.0
    # Ensure rounding to at most 2 decimals.
    assert snapshot["process_cpu_percent"] == round(snapshot["process_cpu_percent"], 2)
    assert snapshot["raw_cpu_percent"] == round(snapshot["raw_cpu_percent"], 2)
    # Process-level CPU snapshot must stay separate from thread metadata.
    assert "threads" not in snapshot
    assert "thread_id" not in snapshot

    json.dumps(snapshot)


def test_memory_monitor_snapshot_schema_and_positive_values() -> None:
    monitor = MemoryMonitor()
    snapshot = monitor.collect()

    assert set(snapshot.keys()) == {"rss_bytes", "vms_bytes", "memory_percent"}
    assert isinstance(snapshot["rss_bytes"], int)
    assert isinstance(snapshot["vms_bytes"], int)
    assert isinstance(snapshot["memory_percent"], float)
    assert snapshot["rss_bytes"] > 0
    assert snapshot["vms_bytes"] > 0
    assert snapshot["memory_percent"] >= 0.0
    assert snapshot["memory_percent"] == round(snapshot["memory_percent"], 2)
    # Process-level memory snapshot must stay separate from thread metadata.
    assert "threads" not in snapshot
    assert "thread_id" not in snapshot

    json.dumps(snapshot)
