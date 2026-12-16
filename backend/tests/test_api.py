
import pytest

from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.main import app
from app.database.connection import Base, get_db


@pytest.fixture
def client():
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
