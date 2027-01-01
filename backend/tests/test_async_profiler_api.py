import asyncio

import pytest

from backend.app.profiler.async_profiler import (
    cleanup_session,
    get_results,
    register_task,
    start_profiling,
    stop_profiling,
)


@pytest.mark.asyncio
async def test_start_profiling_returns_running_session():
    result = start_profiling(
        "api-start-test",
        {"event_loop_interval": 0.005},
    )

    assert result["session_id"] == "api-start-test"
    assert result["profiler_type"] == "async"
    assert result["status"] == "running"

    await stop_profiling("api-start-test")


@pytest.mark.asyncio
async def test_register_task_and_stop_profiling():
    session_id = "api-register-test"
    start_profiling(session_id, {"event_loop_interval": 0.005})

    task = asyncio.create_task(asyncio.sleep(0.02))
    task_id = register_task(session_id, task)

    assert isinstance(task_id, str)

    await task
    result = await stop_profiling(session_id)

    assert result["session_id"] == session_id
    assert result["profiler_type"] == "async"
    assert result["status"] == "completed"
    assert result["metrics"]["total_tasks"] == 1
    assert result["metrics"]["completed_tasks"] == 1


@pytest.mark.asyncio
async def test_get_results_returns_common_response_structure():
    session_id = "api-result-test"
    start_profiling(session_id, {"event_loop_interval": 0.005})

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
    session_id = "api-stop-twice-test"
    start_profiling(session_id, {"event_loop_interval": 0.005})

    first_result = await stop_profiling(session_id)
    second_result = await stop_profiling(session_id)

    assert first_result["status"] == "completed"
    assert second_result["status"] == "completed"


@pytest.mark.asyncio
async def test_duplicate_session_is_rejected():
    session_id = "api-duplicate-test"
    start_profiling(session_id, {"event_loop_interval": 0.005})

    with pytest.raises(ValueError):
        start_profiling(session_id)

    await stop_profiling(session_id)


@pytest.mark.asyncio
async def test_unknown_session_is_rejected():
    with pytest.raises(KeyError):
        get_results("unknown-api-session")

    with pytest.raises(KeyError):
        await stop_profiling("unknown-api-session")


@pytest.mark.asyncio
async def test_register_task_rejects_unknown_session():
    task = asyncio.create_task(asyncio.sleep(0))

    with pytest.raises(KeyError):
        register_task("unknown-api-session", task)

    await task


@pytest.mark.asyncio
async def test_invalid_session_id_is_rejected():
    with pytest.raises(ValueError):
        start_profiling("")

    with pytest.raises(ValueError):
        start_profiling("   ")


@pytest.mark.asyncio
async def test_sessions_keep_task_results_separate():
    first_session = "api-isolation-one"
    second_session = "api-isolation-two"

    start_profiling(first_session, {"event_loop_interval": 0.005})
    start_profiling(second_session, {"event_loop_interval": 0.005})

    first_task = asyncio.create_task(asyncio.sleep(0.01))
    second_task = asyncio.create_task(asyncio.sleep(0.02))

    register_task(first_session, first_task)
    register_task(second_session, second_task)

    await asyncio.gather(first_task, second_task)

    first_result = await stop_profiling(first_session)
    second_result = await stop_profiling(second_session)

    assert first_result["metrics"]["total_tasks"] == 1
    assert second_result["metrics"]["total_tasks"] == 1
    assert first_result["metrics"]["session_id"] == first_session
    assert second_result["metrics"]["session_id"] == second_session


@pytest.mark.asyncio
async def test_cleanup_completed_session():
    session_id = "api-cleanup-test"
    start_profiling(session_id, {"event_loop_interval": 0.005})

    await stop_profiling(session_id)

    assert cleanup_session(session_id) is True

    with pytest.raises(KeyError):
        get_results(session_id)


@pytest.mark.asyncio
async def test_cleanup_rejects_running_session():
    session_id = "api-cleanup-running-test"
    start_profiling(session_id, {"event_loop_interval": 0.005})

    with pytest.raises(RuntimeError):
        cleanup_session(session_id)

    await stop_profiling(session_id)
    cleanup_session(session_id)


def test_cleanup_rejects_unknown_session():
    with pytest.raises(KeyError):
        cleanup_session("unknown-cleanup-session")


@pytest.mark.asyncio
async def test_cleanup_removes_session_from_registry():
    from backend.app.profiler.async_profiler.async_profiler import _sessions

    session_id = "api-cleanup-registry-test"
    start_profiling(session_id, {"event_loop_interval": 0.005})

    await stop_profiling(session_id)
    cleanup_session(session_id)

    assert session_id not in _sessions


@pytest.mark.asyncio
async def test_cleanup_rejects_session_with_active_tasks():
    session_id = "api-cleanup-active-task-test"
    start_profiling(session_id, {"event_loop_interval": 0.005})

    task = asyncio.create_task(asyncio.sleep(0.05))
    register_task(session_id, task)

    await stop_profiling(session_id)

    with pytest.raises(RuntimeError, match="tracked tasks are active"):
        cleanup_session(session_id)

    await task
    assert cleanup_session(session_id) is True
