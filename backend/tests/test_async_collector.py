import asyncio
import pytest

from backend.app.profiler.async_profiler.async_collector import AsyncCollector


@pytest.mark.asyncio
async def test_collect_active_tasks():
    collector = AsyncCollector()
    event = asyncio.Event()

    async def sample_task():
        await event.wait()

    task = asyncio.create_task(sample_task(), name="collector_test_task")

    try:
        records = collector.collect_tasks(session_id="session_001")

        matching = [
            record for record in records
            if record["task_name"] == "collector_test_task"
        ]

        assert len(matching) == 1
        assert matching[0]["status"] == "running"
        assert matching[0]["session_id"] == "session_001"
    finally:
        event.set()
        await task


@pytest.mark.asyncio
async def test_collector_excludes_current_task():
    collector = AsyncCollector()

    records = collector.collect_tasks()

    current_id = str(id(asyncio.current_task()))

    assert all(record["task_id"] != current_id for record in records)


@pytest.mark.asyncio
async def test_event_loop_delay_measurement():
    collector = AsyncCollector()

    result = await collector.measure_event_loop_delay(
        interval=0.001,
        samples=3,
    )

    assert result["sample_count"] == 3
    assert len(result["delays_ms"]) == 3
    assert result["average_delay_ms"] >= 0
    assert result["max_delay_ms"] >= 0


@pytest.mark.asyncio
async def test_invalid_event_loop_interval():
    collector = AsyncCollector()

    with pytest.raises(ValueError):
        await collector.measure_event_loop_delay(interval=0, samples=3)


@pytest.mark.asyncio
async def test_invalid_sample_count():
    collector = AsyncCollector()

    with pytest.raises(ValueError):
        await collector.measure_event_loop_delay(interval=0.001, samples=0)
