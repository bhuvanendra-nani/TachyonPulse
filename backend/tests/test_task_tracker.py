import asyncio
import pytest

from backend.app.profiler.async_profiler.task_tracker import TaskTracker


@pytest.mark.asyncio
async def test_successful_task_tracking():
    tracker = TaskTracker()

    async def sample_task():
        await asyncio.sleep(0.02)
        return "success"

    task = asyncio.create_task(sample_task(), name="success_task")
    task_id = tracker.register_task(task, session_id="session_001")

    await task
    await asyncio.sleep(0)

    record = tracker.get_task(task_id)

    assert record["status"] == "completed"
    assert record["task_name"] == "success_task"
    assert record["session_id"] == "session_001"
    assert record["completed_at"] is not None
    assert record["duration_ms"] >= 0


@pytest.mark.asyncio
async def test_failed_task_tracking():
    tracker = TaskTracker()

    async def failing_task():
        raise ValueError("Test failure")

    task = asyncio.create_task(failing_task())
    task_id = tracker.register_task(task)

    with pytest.raises(ValueError):
        await task

    await asyncio.sleep(0)

    record = tracker.get_task(task_id)

    assert record["status"] == "failed"
    assert record["error"] == "ValueError"


@pytest.mark.asyncio
async def test_cancelled_task_tracking():
    tracker = TaskTracker()
    started = asyncio.Event()

    async def cancellable_task():
        started.set()
        await asyncio.sleep(10)

    task = asyncio.create_task(cancellable_task())
    task_id = tracker.register_task(task)

    await started.wait()
    task.cancel()

    with pytest.raises(asyncio.CancelledError):
        await task

    await asyncio.sleep(0)

    record = tracker.get_task(task_id)

    assert record["status"] == "cancelled"
    assert record["completed_at"] is not None


@pytest.mark.asyncio
async def test_waiting_and_running_status():
    tracker = TaskTracker()
    event = asyncio.Event()

    async def waiting_task():
        await event.wait()

    task = asyncio.create_task(waiting_task())
    task_id = tracker.register_task(task)

    assert tracker.get_task(task_id)["status"] == "running"

    assert tracker.mark_waiting(task_id) is True
    assert tracker.get_task(task_id)["status"] == "waiting"

    assert tracker.mark_running(task_id) is True
    assert tracker.get_task(task_id)["status"] == "running"

    event.set()
    await task
    await asyncio.sleep(0)

    assert tracker.get_task(task_id)["status"] == "completed"

@pytest.mark.asyncio
async def test_successful_task_status_history():
    tracker = TaskTracker()

    async def sample_task():
        await asyncio.sleep(0.01)

    task = asyncio.create_task(sample_task())
    task_id = tracker.register_task(task)

    assert tracker.get_task(task_id)["status_history"][0]["status"] == "running"

    await task
    await asyncio.sleep(0)

    record = tracker.get_task(task_id)

    assert [item["status"] for item in record["status_history"]] == [
        "running",
        "completed",
    ]

    assert all(item["timestamp"] for item in record["status_history"])


@pytest.mark.asyncio
async def test_waiting_running_completed_status_history():
    tracker = TaskTracker()
    event = asyncio.Event()

    async def sample_task():
        await event.wait()

    task = asyncio.create_task(sample_task())
    task_id = tracker.register_task(task)

    assert tracker.mark_waiting(task_id) is True
    assert tracker.mark_running(task_id) is True

    event.set()
    await task
    await asyncio.sleep(0)

    record = tracker.get_task(task_id)

    assert [item["status"] for item in record["status_history"]] == [
        "running",
        "waiting",
        "running",
        "completed",
    ]

@pytest.mark.asyncio
async def test_failed_task_status_history():
    tracker = TaskTracker()

    async def failing_task():
        raise ValueError("Test failure")

    task = asyncio.create_task(failing_task())
    task_id = tracker.register_task(task)

    with pytest.raises(ValueError):
        await task

    await asyncio.sleep(0)

    record = tracker.get_task(task_id)

    assert [item["status"] for item in record["status_history"]] == [
        "running",
        "failed",
    ]


@pytest.mark.asyncio
async def test_cancelled_task_status_history():
    tracker = TaskTracker()
    started = asyncio.Event()

    async def cancellable_task():
        started.set()
        await asyncio.sleep(10)

    task = asyncio.create_task(cancellable_task())
    task_id = tracker.register_task(task)

    await started.wait()
    task.cancel()

    with pytest.raises(asyncio.CancelledError):
        await task

    await asyncio.sleep(0)

    record = tracker.get_task(task_id)

    assert [item["status"] for item in record["status_history"]] == [
        "running",
        "cancelled",
    ]

@pytest.mark.asyncio
async def test_returned_history_cannot_modify_tracker_data():
    tracker = TaskTracker()

    async def sample_task():
        await asyncio.sleep(0.01)

    task = asyncio.create_task(sample_task())
    task_id = tracker.register_task(task)

    record = tracker.get_task(task_id)
    record["status_history"][0]["status"] = "corrupted"
    record["status_history"].append({
        "status": "invalid",
        "timestamp": "invalid",
    })

    await task
    await asyncio.sleep(0)

    original_record = tracker.get_task(task_id)

    assert original_record["status_history"][0]["status"] == "running"
    assert all(
        item["status"] != "corrupted"
        and item["status"] != "invalid"
        for item in original_record["status_history"]
    )

@pytest.mark.asyncio
async def test_terminal_task_cannot_change_status():
    tracker = TaskTracker()

    async def sample_task():
        return "done"

    task = asyncio.create_task(sample_task())
    task_id = tracker.register_task(task)

    await task
    await asyncio.sleep(0)

    assert tracker.mark_waiting(task_id) is False
    assert tracker.mark_running(task_id) is False
    assert tracker.get_task(task_id)["status"] == "completed"


@pytest.mark.asyncio
async def test_invalid_status_transitions_are_rejected():
    tracker = TaskTracker()

    async def sample_task():
        await asyncio.sleep(0.01)

    task = asyncio.create_task(sample_task())
    task_id = tracker.register_task(task)

    assert tracker.mark_running(task_id) is False
    assert tracker.mark_waiting("unknown-task") is False

    await task
    await asyncio.sleep(0)

    assert tracker.mark_waiting(task_id) is False


@pytest.mark.asyncio
async def test_clear_removes_task_history():
    tracker = TaskTracker()

    async def sample_task():
        await asyncio.sleep(0.01)

    task = asyncio.create_task(sample_task())
    task_id = tracker.register_task(task)

    await task
    await asyncio.sleep(0)

    assert tracker.get_task(task_id)["status_history"]

    tracker.clear()

    assert tracker.get_task(task_id) is None
    assert tracker.get_all_tasks() == []

@pytest.mark.asyncio
async def test_task_retry_tracking():
    tracker = TaskTracker()

    async def sample_task():
        await asyncio.sleep(0.05)

    task = asyncio.create_task(sample_task(), name="retry_task")
    task_id = tracker.register_task(task)

    assert tracker.record_retry(task_id, reason="Temporary network error") is True
    assert tracker.record_retry(task_id, reason="Service unavailable") is True

    record = tracker.get_task(task_id)

    assert record["retry_count"] == 2
    assert len(record["retry_history"]) == 2
    assert record["retry_history"][0]["attempt"] == 1
    assert record["retry_history"][0]["reason"] == "Temporary network error"
    assert record["retry_history"][1]["attempt"] == 2
    assert all(item["timestamp"] for item in record["retry_history"])

    await task
    await asyncio.sleep(0)


@pytest.mark.asyncio
async def test_retry_tracking_rejects_unknown_and_terminal_tasks():
    tracker = TaskTracker()

    async def sample_task():
        return "done"

    task = asyncio.create_task(sample_task())
    task_id = tracker.register_task(task)

    assert tracker.record_retry("unknown-task") is False

    await task
    await asyncio.sleep(0)

    assert tracker.record_retry(task_id) is False


@pytest.mark.asyncio
async def test_retry_history_is_protected_from_external_modification():
    tracker = TaskTracker()

    async def sample_task():
        await asyncio.sleep(0.05)

    task = asyncio.create_task(sample_task())
    task_id = tracker.register_task(task)

    tracker.record_retry(task_id, reason="Temporary error")

    record = tracker.get_task(task_id)
    record["retry_history"][0]["reason"] = "corrupted"
    record["retry_history"].clear()

    original = tracker.get_task(task_id)

    assert original["retry_count"] == 1
    assert original["retry_history"][0]["reason"] == "Temporary error"

    await task
    await asyncio.sleep(0)
