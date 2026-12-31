
import pytest
from app.profiler.runtime import profiler_registry
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.profiler.function_profiler import FunctionProfiler

from app.main import app
from app.database.connection import Base, get_db


@pytest.fixture
def client(monkeypatch):
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool
    )

    TestingSessionLocal = sessionmaker(
        autocommit=False,
        autoflush=False,
        bind=engine
    )

    Base.metadata.create_all(bind=engine)

    def override_get_db():
        db = TestingSessionLocal()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db
    monkeypatch.setattr(profiler_registry, "_profilers", {})

    with TestClient(app) as test_client:
        yield test_client

    app.dependency_overrides.pop(get_db, None)
    Base.metadata.drop_all(bind=engine)
    engine.dispose()


def test_root(client):
    response = client.get("/")
    assert response.status_code == 200
    assert response.json()["message"] == "Welcome to TachyonPulse"


def test_health(client):
    response = client.get("/api/health")
    assert response.status_code == 200
    assert response.json()["status"] == "healthy"


def test_status(client):
    response = client.get("/api/status")
    assert response.status_code == 200
    assert response.json()["message"] == "TachyonPulse backend is running"


def test_create_and_get_profiling_result(client):
    session_response = client.post(
        "/api/sessions",
        json={
            "project_name": "Test Project",
            "profiling_type": "function"
        }
    )

    assert session_response.status_code == 200
    session_id = session_response.json()["id"]

    result_response = client.post(
        "/api/results",
        json={
            "session_id": session_id,
            "profiler_type": "function",
            "status": "completed",
            "duration_ms": 125.5,
            "metrics": {"function_calls": 150}
        }
    )

    assert result_response.status_code == 200
    assert result_response.json()["session_id"] == session_id

    all_results = client.get("/api/results")
    assert all_results.status_code == 200
    assert len(all_results.json()) == 1

    session_results = client.get(
        f"/api/sessions/{session_id}/results"
    )

    assert session_results.status_code == 200
    assert len(session_results.json()) == 1


def test_result_for_missing_session(client):
    response = client.post(
        "/api/results",
        json={
            "session_id": 999,
            "profiler_type": "function",
            "status": "completed",
            "duration_ms": 100,
            "metrics": {}
        }
    )

    assert response.status_code == 404
    assert response.json()["detail"] == "Profiling session not found"


def test_start_session_with_unregistered_profiler(client):
    session_response = client.post(
        "/api/sessions",
        json={
            "project_name": "Test Project",
            "profiling_type": "function"
        }
    )

    session_id = session_response.json()["id"]

    response = client.post(
        f"/api/sessions/{session_id}/start",
        json={"config": {}}
    )

    assert response.status_code == 503
    assert "not available" in response.json()["detail"]


def test_start_nonexistent_session(client):
    response = client.post(
        "/api/sessions/999/start",
        json={"config": {}}
    )

    assert response.status_code == 404


def test_stop_nonexistent_session(client):
    response = client.post(
        "/api/sessions/999/stop"
    )

    assert response.status_code == 404


def test_complete_profiling_api_lifecycle(client):

    class DummyProfiler:
        def start_profiling(self, session_id, config):
            self.started = True

        def stop_profiling(self, session_id):
            self.stopped = True

        def get_results(self, session_id):
            return {
              "session_id": session_id,
              "profiler_type": "function",
              "status": "completed",
    "duration_ms": 150.5,
    "metrics": {
        "function_calls": 100
    }
}

    profiler_registry.register("function", DummyProfiler())

    # 1. Create session
    create_response = client.post(
        "/api/sessions",
        json={
            "project_name": "Integration Test",
            "profiling_type": "function"
        }
    )

    assert create_response.status_code == 200
    session_id = create_response.json()["id"]
    assert create_response.json()["status"] == "pending"

    # 2. Start profiling
    start_response = client.post(
        f"/api/sessions/{session_id}/start",
        json={"config": {}}
    )

    assert start_response.status_code == 200
    assert start_response.json()["status"] == "running"

    # 3. Stop profiling
    stop_response = client.post(
        f"/api/sessions/{session_id}/stop"
    )

    assert stop_response.status_code == 200
    assert stop_response.json()["status"] == "completed"

    # 4. Verify saved results
    results_response = client.get(
        f"/api/sessions/{session_id}/results"
    )

    assert results_response.status_code == 200
    assert len(results_response.json()) == 1

    result = results_response.json()[0]

    assert result["session_id"] == session_id
    assert result["profiler_type"] == "function"
    assert result["duration_ms"] == 150.5
    assert result["metrics"]["function_calls"] == 100


def test_real_function_profiler_api_lifecycle(client):
    profiler_registry.register("function", FunctionProfiler())

    def workload():
        return sum(range(10000))

    # Create session
    create_response = client.post(
        "/api/sessions",
        json={
            "project_name": "Function Profiler Integration",
            "profiling_type": "function"
        }
    )
    assert create_response.status_code == 200

    session_id = create_response.json()["id"]

    # Start profiling
    start_response = client.post(
        f"/api/sessions/{session_id}/start",
        json={"config": {"slow_function_threshold_ms": 0}}
    )
    assert start_response.status_code == 200
    assert start_response.json()["status"] == "running"

    # Execute workload while profiler is active
    workload()

    # Stop profiling
    stop_response = client.post(
        f"/api/sessions/{session_id}/stop"
    )
    assert stop_response.status_code == 200
    assert stop_response.json()["status"] == "completed"

    # Verify persisted function metrics
    results_response = client.get(
        f"/api/sessions/{session_id}/results"
    )
    assert results_response.status_code == 200

    results = results_response.json()
    assert len(results) == 1

    result = results[0]
    assert result["profiler_type"] == "function"
    assert result["status"] == "completed"
    assert result["metrics"]["total_functions"] > 0
    assert result["metrics"]["total_calls"] > 0
from pathlib import Path
import time

from app.profiler.runtime import runtime_manager


def test_external_function_profiler_api_lifecycle(client, tmp_path):
    script = tmp_path / "external_app.py"
    script.write_text(
        """
import time

def calculate():
    return sum(number * number for number in range(10000))

def main():
    while True:
        calculate()
        time.sleep(0.05)

if __name__ == "__main__":
    main()
""",
        encoding="utf-8"
    )

    profiler_registry.register("function", FunctionProfiler())

    create_response = client.post(
        "/api/sessions",
        json={
            "project_name": "External Application Integration",
            "profiling_type": "function",
            "project_path": str(script)
        }
    )
    assert create_response.status_code == 200, create_response.text
    session_id = create_response.json()["id"]

    try:
        start_response = client.post(
            f"/api/sessions/{session_id}/start",
            json={"config": {}}
        )
        assert start_response.status_code == 200, start_response.text

        time.sleep(1)

        stop_response = client.post(
            f"/api/sessions/{session_id}/stop"
        )
        assert stop_response.status_code == 200, stop_response.text
        assert stop_response.json()["status"] == "completed"

        results_response = client.get(
            f"/api/sessions/{session_id}/results"
        )
        assert results_response.status_code == 200

        results = results_response.json()
        assert len(results) == 1

        metrics = results[0]["metrics"]
        assert metrics["total_functions"] > 0
        assert metrics["total_calls"] > 0
        assert any(
            "calculate" in item["function_name"]
            for item in metrics["functions"]
        )
    finally:
        process = runtime_manager.processes.get(session_id)
        if process and process.poll() is None:
            runtime_manager.stop_profiled_process(session_id)
