
import pytest

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.database.connection import Base
from app.models.session import ProfilingSession
from app.models.profiling_result import ProfilingResult
from app.profiler.registry import ProfilerRegistry
from app.services.session_service import SessionService


class SyncDummyProfiler:
    def start_profiling(self, session_id, config):
        pass

    def stop_profiling(self, session_id):
        pass

    def get_results(self, session_id):
        return {
            "session_id": session_id,
            "profiler_type": "function",
            "status": "completed",
            "duration_ms": 125.5,
            "metrics": {"function_calls": 100}
        }


class AsyncDummyProfiler:
    def start_profiling(self, session_id, config):
        pass

    async def stop_profiling(self, session_id):
        pass

    def get_results(self, session_id):
        return {
            "session_id": session_id,
            "profiler_type": "async",
            "status": "completed",
            "duration_ms": 200,
            "metrics": {"task_count": 10}
        }


@pytest.fixture
def db():
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool
    )

    Base.metadata.create_all(bind=engine)

    TestingSessionLocal = sessionmaker(bind=engine)
    session = TestingSessionLocal()

    yield session

    session.close()
    Base.metadata.drop_all(bind=engine)
    engine.dispose()


def create_test_session(db, profiler_type):
    session = ProfilingSession(
        project_name="Test Project",
        profiling_type=profiler_type,
        status="pending"
    )

    db.add(session)
    db.commit()
    db.refresh(session)

    return session


@pytest.mark.asyncio
async def test_sync_profiler_lifecycle(db):
    registry = ProfilerRegistry()
    registry.register("function", SyncDummyProfiler())

    service = SessionService(registry)

    session = create_test_session(db, "function")

    started = await service.start_session(db, session.id)
    assert started.status == "running"

    completed = await service.stop_session(db, session.id)
    assert completed.status == "completed"

    results = db.query(ProfilingResult).filter_by(
        session_id=session.id
    ).all()

    assert len(results) == 1
    assert results[0].duration_ms == 125.5


@pytest.mark.asyncio
async def test_async_profiler_lifecycle(db):
    registry = ProfilerRegistry()
    registry.register("async", AsyncDummyProfiler())

    service = SessionService(registry)

    session = create_test_session(db, "async")

    started = await service.start_session(db, session.id)
    assert started.status == "running"

    completed = await service.stop_session(db, session.id)
    assert completed.status == "completed"

    results = db.query(ProfilingResult).filter_by(
        session_id=session.id
    ).all()

    assert len(results) == 1
    assert results[0].duration_ms == 200
