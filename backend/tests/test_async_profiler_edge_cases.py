import asyncio

import uuid
import time

import pytest

from backend.app.profiler.async_profiler import (
    TaskTracker,
    AsyncCollector,
)


@pytest.mark.asyncio
async def test_duplicate_task_registration():
    tracker = TaskTracker()

    async def sample():
        await asyncio.sleep(0.01)

    task = asyncio.create_task(sample())

    try:
        first_id = tracker.register_task(task)
        second_id = tracker.register_task(task)

        assert first_id == second_id
        assert len(tracker.get_all_tasks()) == 1

        await task
        await asyncio.sleep(0)

    finally:
        if not task.done():
            task.cancel()
            await asyncio.gather(task, return_exceptions=True)


@pytest.mark.asyncio
async def test_duplicate_task_registration_rejects_different_sessions():
    tracker = TaskTracker()
    collector = AsyncCollector(tracker)
    event = asyncio.Event()

    async def sample():
        await event.wait()

    task = asyncio.create_task(sample())

    try:
        first_id = collector.register_task(task, session_id="session_a")
        second_id = collector.register_task(task, session_id="session_a")

        assert first_id == second_id

        with pytest.raises(ValueError, match="different session"):
            collector.register_task(task, session_id="session_b")

        assert len(collector.collect_tasks("session_a")) == 1
        assert collector.collect_tasks("session_b") == []
        assert tracker.get_task(first_id)["session_id"] == "session_a"

    finally:
        event.set()
        await task
        await asyncio.sleep(0)


@pytest.mark.asyncio
async def test_register_invalid_task():
    tracker = TaskTracker()

    with pytest.raises(TypeError):
        tracker.register_task("not an asyncio task")


@pytest.mark.asyncio
async def test_clear_tracker():
    tracker = TaskTracker()

    async def sample():
        await asyncio.sleep(0.01)

    task = asyncio.create_task(sample())
    tracker.register_task(task)

    assert len(tracker.get_all_tasks()) == 1

    tracker.clear()

    assert tracker.get_all_tasks() == []

    await task
    await asyncio.sleep(0)

    assert tracker.get_all_tasks() == []


@pytest.mark.asyncio
async def test_repeated_collection_does_not_duplicate_tasks():
    tracker = TaskTracker()
    collector = AsyncCollector(tracker)
    event = asyncio.Event()

    async def sample():
        await event.wait()

    task = asyncio.create_task(sample(), name="repeated_collection_task")

    try:
        collector.register_task(task, session_id="session_a")

        first = collector.collect_tasks(session_id="session_a")
        second = collector.collect_tasks(session_id="session_a")

        task_id = tracker.get_all_tasks()[0]["task_id"]

        assert str(uuid.UUID(task_id)) == task_id

        assert any(record["task_id"] == task_id for record in first)
        assert any(record["task_id"] == task_id for record in second)
        assert len(tracker.get_all_tasks()) == 1

    finally:
        event.set()
        await task


@pytest.mark.asyncio
async def test_event_loop_delay_detects_blocking_work():
    collector = AsyncCollector()

    async def block_event_loop():
        await asyncio.sleep(0.002)

        start = time.perf_counter()

        while time.perf_counter() - start < 0.03:
            pass

    blocker = asyncio.create_task(block_event_loop())

    try:
        metrics = await collector.measure_event_loop_delay(
            interval=0.001,
            samples=5,
        )

        await blocker

        assert metrics["sample_count"] == 5
        assert metrics["max_delay_ms"] >= 10

    finally:
        if not blocker.done():
            blocker.cancel()
            await asyncio.gather(blocker, return_exceptions=True)
