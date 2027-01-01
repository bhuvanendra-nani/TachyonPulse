import asyncio

import pytest

from backend.app.profiler.async_profiler.async_analyzer import AsyncAnalyzer
from backend.app.profiler.async_profiler.async_collector import AsyncCollector
from backend.app.profiler.async_profiler.task_tracker import TaskTracker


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


# Integration with Member 4's actual SessionService and database persistence.

import sys
import types
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, sessionmaker
from sqlalchemy.pool import StaticPool


class IntegrationBase(DeclarativeBase):
    pass


# Prevent the test from initializing Member 4's MySQL connection.
test_connection = types.ModuleType("app.database.connection")
test_connection.Base = IntegrationBase
sys.modules["app.database.connection"] = test_connection

import app.profiler.async_profiler.async_profiler as async_profiler_module
from app.models.profiling_result import ProfilingResult
from app.models.session import ProfilingSession
from app.profiler.registry import ProfilerRegistry
from app.services.session_service import SessionService


@pytest.fixture
def session_service_db():
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )

    IntegrationBase.metadata.create_all(bind=engine)

    TestingSessionLocal = sessionmaker(bind=engine)
    session = TestingSessionLocal()

    yield session

    session.close()
    IntegrationBase.metadata.drop_all(bind=engine)
    engine.dispose()



@pytest.mark.asyncio
async def test_async_profiler_with_actual_session_service(session_service_db):
    registry = ProfilerRegistry()
    registry.register("async", async_profiler_module)

    service = SessionService(registry)

    session = ProfilingSession(
        project_name="Async Profiler Integration Test",
        profiling_type="async",
        status="pending",
    )

    session_service_db.add(session)
    session_service_db.commit()
    session_service_db.refresh(session)

    task = None
    persisted_result = None
    cleanup_completed = False

    try:
        started = await service.start_session(
            session_service_db,
            session.id,
            config={
                "event_loop_interval": 0.001,
                "event_loop_samples": 1,
            },
        )

        assert started.status == "running"

        async def sample_work():
            await asyncio.sleep(0.01)
            return "completed"

        task = asyncio.create_task(
            sample_work(),
            name="session_service_async_task",
        )

        async_profiler_module.register_task(str(session.id), task)

        assert await task == "completed"

        await asyncio.sleep(0)

        completed = await service.stop_session(
            session_service_db,
            session.id,
        )

        assert completed.status == "completed"

        persisted_result = session_service_db.query(
            ProfilingResult
        ).filter_by(
            session_id=session.id
        ).first()

        assert persisted_result is not None
        assert persisted_result.session_id == session.id
        assert persisted_result.profiler_type == "async"
        assert persisted_result.status == "completed"
        assert persisted_result.duration_ms >= 0

        assert persisted_result.metrics["total_tasks"] == 1
        assert persisted_result.metrics["completed_tasks"] == 1
        assert persisted_result.metrics["running_tasks"] == 0
        assert persisted_result.metrics["failed_tasks"] == 0
        assert persisted_result.metrics["cancelled_tasks"] == 0

        # Cleanup is allowed only after the result has been persisted.
        assert persisted_result.id is not None

        async_profiler_module.cleanup_session(str(session.id))
        cleanup_completed = True

    finally:
        if task is not None and not task.done():
            await task

        if persisted_result is not None and not cleanup_completed:
            async_profiler_module.cleanup_session(str(session.id))


@pytest.mark.asyncio
async def test_async_profiler_persists_task_failure_analysis(session_service_db):
    registry = ProfilerRegistry()
    registry.register("async", async_profiler_module)
    service = SessionService(registry)

    session = ProfilingSession(
        project_name="Async Failure Analysis Test",
        profiling_type="async",
        status="pending",
    )

    session_service_db.add(session)
    session_service_db.commit()
    session_service_db.refresh(session)

    try:
        await service.start_session(
            session_service_db,
            session.id,
            config={
                "event_loop_interval": 0.001,
                "event_loop_samples": 1,
            },
        )

        async def failing_work():
            raise ValueError("Intentional integration-test failure")

        task = asyncio.create_task(
            failing_work(),
            name="failure_analysis_task",
        )

        async_profiler_module.register_task(str(session.id), task)

        with pytest.raises(ValueError):
            await task

        await asyncio.sleep(0)

        completed = await service.stop_session(
            session_service_db,
            session.id,
        )

        assert completed.status == "completed"

        persisted_result = session_service_db.query(
            ProfilingResult
        ).filter_by(session_id=session.id).first()

        assert persisted_result is not None
        assert persisted_result.metrics["failure_count"] == 1
        assert persisted_result.metrics["failure_rate_percent"] == 100.0
        assert persisted_result.metrics["failure_types"] == {
            "ValueError": 1
        }
        assert persisted_result.metrics["failed_task_details"][0][
            "task_name"
        ] == "failure_analysis_task"

    finally:
        state = async_profiler_module._sessions.get(str(session.id))
        if state is not None and state["status"] != "running":
            async_profiler_module.cleanup_session(str(session.id))
