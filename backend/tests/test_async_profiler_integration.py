import asyncio
import pytest

from backend.app.profiler.async_profiler.task_tracker import TaskTracker
from backend.app.profiler.async_profiler.async_collector import AsyncCollector
from backend.app.profiler.async_profiler.async_analyzer import AsyncAnalyzer


@pytest.mark.asyncio
async def test_complete_async_profiler_workflow():
    tracker = TaskTracker()
    collector = AsyncCollector(tracker)
    analyzer = AsyncAnalyzer(
        tracker,
        slow_task_threshold_ms=0,
    )

    release_task = asyncio.Event()

    async def sample_work():
        await release_task.wait()
        return "completed"

    task = asyncio.create_task(
        sample_work(),
        name="integration_sample_task",
    )

    try:
        collector.register_task(task, session_id="integration_session")

        collected = collector.collect_tasks(
            session_id="integration_session"
        )

        matching = [
            record for record in collected
            if record["task_name"] == "integration_sample_task"
        ]

        assert len(matching) == 1
        assert matching[0]["status"] == "running"

        task_id = matching[0]["task_id"]

        release_task.set()
        result = await task

        assert result == "completed"

        await asyncio.sleep(0)

        tracked = tracker.get_task(task_id)

        assert tracked is not None
        assert tracked["status"] == "completed"
        assert tracked["duration_ms"] is not None
        assert tracked["duration_ms"] >= 0

        report = analyzer.generate_report(
            session_id="integration_session"
        )

        assert report["total_tasks"] == 1
        assert report["completed_tasks"] == 1
        assert report["running_tasks"] == 0
        assert report["failed_tasks"] == 0
        assert report["cancelled_tasks"] == 0
        assert report["average_duration_ms"] is not None
        assert report["slow_task_count"] == 1

    finally:
        if not task.done():
            release_task.set()
            await task


@pytest.mark.asyncio
async def test_profiler_collects_event_loop_metrics():
    tracker = TaskTracker()
    collector = AsyncCollector(tracker)

    metrics = await collector.measure_event_loop_delay(
        interval=0.001,
        samples=3,
    )

    assert metrics["sample_count"] == 3
    assert len(metrics["delays_ms"]) == 3
    assert metrics["average_delay_ms"] >= 0
    assert metrics["max_delay_ms"] >= 0


@pytest.mark.asyncio
async def test_sessions_do_not_mix_tasks():
    tracker = TaskTracker()
    collector = AsyncCollector(tracker)

    first_event = asyncio.Event()
    second_event = asyncio.Event()

    async def wait_for_event(event):
        await event.wait()

    first_task = asyncio.create_task(
        wait_for_event(first_event),
        name="session_a_task",
    )
    second_task = asyncio.create_task(
        wait_for_event(second_event),
        name="session_b_task",
    )

    try:
        collector.register_task(first_task, session_id="session_a")
        collector.register_task(second_task, session_id="session_b")

        session_a_records = collector.collect_tasks("session_a")
        session_b_records = collector.collect_tasks("session_b")

        assert [r["task_name"] for r in session_a_records] == ["session_a_task"]
        assert [r["task_name"] for r in session_b_records] == ["session_b_task"]

    finally:
        first_event.set()
        second_event.set()
        await asyncio.gather(first_task, second_task)
