import inspect
from typing import Any

from sqlalchemy.orm import Session

from app.profiler.registry import ProfilerRegistry
from app.repositories import session_repository
from app.schemas.profiling_result import ProfilingResultCreate
from app.services import profiling_result_service


class SessionNotFoundError(Exception):
    pass


class SessionConflictError(Exception):
    pass


class ProfilerUnavailableError(Exception):
    pass


class SessionService:

    def __init__(self, registry: ProfilerRegistry):
        self.registry = registry

    def _get_profiler(self, profiler_type: str):
        try:
            return self.registry.get(profiler_type)
        except ValueError as error:
            raise ProfilerUnavailableError(
                f"Profiler '{profiler_type}' is not available"
            ) from error

    async def start_session(
        self,
        db: Session,
        session_id: int,
        config: dict[str, Any] | None = None
    ):
        session = session_repository.get_session_by_id(
            db, session_id
        )

        if session is None:
            raise SessionNotFoundError("Profiling session not found")

        if session.status != "pending":
            raise SessionConflictError(
                "Session is not in pending state"
            )

        profiler = self._get_profiler(session.profiling_type)

        try:
            profiler.start_profiling(str(session_id), config or {})

            return session_repository.update_session_status(
                db, session_id, "running"
            )

        except Exception:
            session_repository.update_session_status(
                db, session_id, "failed"
            )
            raise

    async def stop_session(
        self,
        db: Session,
        session_id: int
    ):
        session = session_repository.get_session_by_id(
            db, session_id
        )

        if session is None:
            raise SessionNotFoundError("Profiling session not found")

        if session.status != "running":
            raise SessionConflictError("Session is not running")

        profiler = self._get_profiler(session.profiling_type)

        try:
            stop_result = profiler.stop_profiling(str(session_id))

            if inspect.isawaitable(stop_result):
                await stop_result

            profiler_result = profiler.get_results(str(session_id))

            if profiler_result.get("status") != "completed":
                raise RuntimeError("Profiler did not complete successfully")

            result_data = ProfilingResultCreate(
              session_id=session_id,
              profiler_type=session.profiling_type,
              status="completed",
              duration_ms=float(profiler_result.get("duration_ms", 0)),
              metrics=profiler_result.get("metrics", {})
            )
            profiling_result_service.save_profiling_result(
                db, result_data
            )

            return session_repository.update_session_status(
                db, session_id, "completed"
            )

        except Exception:
            session_repository.update_session_status(
                db, session_id, "failed"
            )
            raise
