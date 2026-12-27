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
        collector.register_task(task, session_id=301)
        records = collector.collect_tasks(session_id=301)

        matching = [
            record for record in records
            if record["task_name"] == "collector_test_task"
        ]

        assert len(matching) == 1
        assert matching[0]["status"] == "running"
        assert matching[0]["session_id"] == 301
    finally:
        event.set()
        await task


@pytest.mark.asyncio
async def test_collector_does_not_include_unregistered_current_task():
    collector = AsyncCollector()

    records = collector.collect_tasks(session_id=301)

    current_id = str(id(asyncio.current_task()))

    assert all(record["task_id"] != current_id for record in records)


@pytest.mark.asyncio
async def test_collector_requires_session_id():
    collector = AsyncCollector()

    with pytest.raises(TypeError):
        collector.collect_tasks(session_id="")

    with pytest.raises(TypeError):
        collector.register_task(asyncio.current_task(), session_id="")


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

@pytest.mark.asyncio
async def test_invalid_event_loop_intervals():
    collector = AsyncCollector()

    invalid_intervals = [
        0,
        -0.1,
        True,
        "0.1",
        float("nan"),
        float("inf"),
        float("-inf"),
    ]

    for interval in invalid_intervals:
        with pytest.raises(ValueError):
            await collector.measure_event_loop_delay(
                interval=interval,
                samples=1,
            )


@pytest.mark.asyncio
async def test_collected_records_include_status_history():
    collector = AsyncCollector()
    event = asyncio.Event()

    async def sample_task():
        await event.wait()

    task = asyncio.create_task(sample_task())

    try:
        collector.register_task(task, session_id=302)
        records = collector.collect_tasks(302)

        assert len(records) == 1
        assert records[0]["status_history"][0]["status"] == "running"
        assert records[0]["status_history"][0]["timestamp"]
    finally:
        event.set()
        await task

@pytest.mark.asyncio
async def test_collector_keeps_multiple_sessions_isolated():
    collector = AsyncCollector()
    event = asyncio.Event()

    async def sample_task():
        await event.wait()

    task_a = asyncio.create_task(sample_task(), name="session_a_task")
    task_b = asyncio.create_task(sample_task(), name="session_b_task")

    try:
        collector.register_task(task_a, session_id=303)
        collector.register_task(task_b, session_id=304)

        records_a = collector.collect_tasks(303)
        records_b = collector.collect_tasks(304)

        assert len(records_a) == 1
        assert len(records_b) == 1

        assert records_a[0]["task_name"] == "session_a_task"
        assert records_b[0]["task_name"] == "session_b_task"

        assert all(record["session_id"] == 303 for record in records_a)
        assert all(record["session_id"] == 304 for record in records_b)

    finally:
        event.set()
        await asyncio.gather(task_a, task_b)

@pytest.mark.asyncio
async def test_discover_active_tasks_returns_unfinished_tasks():
    collector = AsyncCollector()
    event = asyncio.Event()

    async def sample_task():
        await event.wait()

    task = asyncio.create_task(sample_task(), name="discovery_test_task")

    try:
        discovered = collector.discover_active_tasks()

        assert task in discovered
        assert all(not item.done() for item in discovered)

    finally:
        event.set()
        await task


@pytest.mark.asyncio
async def test_discover_active_tasks_does_not_register_tasks():
    collector = AsyncCollector()
    event = asyncio.Event()

    async def sample_task():
        await event.wait()

    task = asyncio.create_task(sample_task())

    try:
        collector.discover_active_tasks()

        assert collector.tracker.get_all_tasks() == []

    finally:
        event.set()
        await task


@pytest.mark.asyncio
async def test_discover_active_tasks_returns_empty_after_completion():
    collector = AsyncCollector()

    async def sample_task():
        return "completed"

    task = asyncio.create_task(sample_task())
    await task

    discovered = collector.discover_active_tasks()

    assert task not in discovered

def test_event_loop_delay_threshold_configuration():
    collector = AsyncCollector(event_loop_delay_threshold_ms=25)

    assert collector.event_loop_delay_threshold_ms == 25.0


@pytest.mark.parametrize(
    "threshold",
    [-1, True, "100", float("nan"), float("inf"), float("-inf")],
)
def test_invalid_event_loop_delay_threshold(threshold):
    with pytest.raises(ValueError):
        AsyncCollector(event_loop_delay_threshold_ms=threshold)


@pytest.mark.asyncio
async def test_event_loop_delay_threshold_is_exceeded():
    collector = AsyncCollector(event_loop_delay_threshold_ms=0)

    metrics = await collector.measure_event_loop_delay(
        interval=0.001,
        samples=2,
    )

    assert metrics["threshold_ms"] == 0.0
    assert metrics["threshold_exceeded"] is True


@pytest.mark.asyncio
async def test_event_loop_delay_below_threshold_is_not_exceeded():
    collector = AsyncCollector(event_loop_delay_threshold_ms=100000)

    metrics = await collector.measure_event_loop_delay(
        interval=0.001,
        samples=2,
    )

    assert metrics["threshold_ms"] == 100000.0
    assert metrics["threshold_exceeded"] is False


@pytest.mark.asyncio
async def test_collector_rejects_string_session_id():
    collector = AsyncCollector()

    with pytest.raises(TypeError):
        collector.collect_tasks(session_id="305")
