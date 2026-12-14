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
