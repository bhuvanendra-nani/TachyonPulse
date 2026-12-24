import asyncio

import pytest

from backend.app.profiler.async_profiler import (
    start_profiling,
    register_task,
    stop_profiling,
    get_results,
    cleanup_session,
)


@pytest.mark.asyncio
async def test_start_profiling_returns_none():
    result = start_profiling(
        101,
        {"event_loop_interval": 0.005},
    )

    assert result is None

    await stop_profiling(101)


@pytest.mark.asyncio
async def test_register_task_and_stop_profiling():
    session_id = 102
    start_result = start_profiling(
        session_id,
        {"event_loop_interval": 0.005},
    )

    assert start_result is None

    task = asyncio.create_task(asyncio.sleep(0.02))
    task_id = register_task(session_id, task)

    assert isinstance(task_id, str)

    await task
    stop_result = await stop_profiling(session_id)

    assert stop_result is None

    result = get_results(session_id)

    assert result["session_id"] == session_id
    assert result["profiler_type"] == "async"
    assert result["status"] == "completed"
    assert result["metrics"]["total_tasks"] == 1
    assert result["metrics"]["completed_tasks"] == 1


@pytest.mark.asyncio
async def test_get_results_returns_report_structure():
    session_id = 103
    start_profiling(
        session_id,
        {"event_loop_interval": 0.005},
    )

    result = get_results(session_id)

    assert set(result) == {
        "session_id",
        "profiler_type",
        "status",
        "timestamp",
        "duration_ms",
        "metrics",
    }
    assert result["status"] == "running"
    assert result["metrics"]["session_id"] == session_id

    await stop_profiling(session_id)


@pytest.mark.asyncio
async def test_stop_profiling_can_be_called_twice():
    session_id = 104
    start_profiling(
        session_id,
        {"event_loop_interval": 0.005},
    )

    first_result = await stop_profiling(session_id)
    second_result = await stop_profiling(session_id)

    assert first_result is None
    assert second_result is None

    result = get_results(session_id)
    assert result["status"] == "completed"


@pytest.mark.asyncio
async def test_duplicate_session_is_rejected():
    session_id = 105
    start_profiling(session_id)

    with pytest.raises(ValueError):
        start_profiling(session_id)

    await stop_profiling(session_id)


@pytest.mark.asyncio
async def test_unknown_session_is_rejected():
    with pytest.raises(KeyError):
        get_results(999)

    with pytest.raises(KeyError):
        await stop_profiling(999)


@pytest.mark.asyncio
async def test_register_task_rejects_unknown_session():
    task = asyncio.create_task(asyncio.sleep(0))

    with pytest.raises(KeyError):
        register_task(998, task)

    await task


@pytest.mark.asyncio
async def test_invalid_session_id_is_rejected():
    with pytest.raises(TypeError):
        start_profiling("106")

    with pytest.raises(TypeError):
        start_profiling(None)

    with pytest.raises(TypeError):
        start_profiling(True)


@pytest.mark.asyncio
async def test_sessions_keep_task_results_separate():
    first_session = 107
    second_session = 108

    start_profiling(
        first_session,
        {"event_loop_interval": 0.005},
    )
    start_profiling(
        second_session,
        {"event_loop_interval": 0.005},
    )

    first_task = asyncio.create_task(asyncio.sleep(0.01))
    second_task = asyncio.create_task(asyncio.sleep(0.02))

    register_task(first_session, first_task)
    register_task(second_session, second_task)

    await asyncio.gather(first_task, second_task)

    first_stop = await stop_profiling(first_session)
    second_stop = await stop_profiling(second_session)

    assert first_stop is None
    assert second_stop is None

    first_result = get_results(first_session)
    second_result = get_results(second_session)

    assert first_result["metrics"]["total_tasks"] == 1
    assert second_result["metrics"]["total_tasks"] == 1
    assert first_result["metrics"]["session_id"] == first_session
    assert second_result["metrics"]["session_id"] == second_session



@pytest.mark.asyncio
async def test_cleanup_session_releases_completed_session():
    session_id = 109
    start_profiling(session_id)

    task = asyncio.create_task(asyncio.sleep(0))
    register_task(session_id, task)
    await task
    await stop_profiling(session_id)

    result = get_results(session_id)
    assert result["metrics"]["total_tasks"] == 1

    cleanup_session(session_id)

    with pytest.raises(KeyError):
        get_results(session_id)


@pytest.mark.asyncio
async def test_cleanup_session_rejects_running_session():
    session_id = 110
    start_profiling(session_id)

    with pytest.raises(RuntimeError):
        cleanup_session(session_id)

    await stop_profiling(session_id)
    cleanup_session(session_id)


def test_cleanup_session_rejects_unknown_session():
    with pytest.raises(KeyError):
        cleanup_session(999)


def test_cleanup_session_rejects_invalid_session_id():
    with pytest.raises(TypeError):
        cleanup_session("109")
