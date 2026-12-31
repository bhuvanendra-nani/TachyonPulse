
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

    def __init__(self, registry: ProfilerRegistry, runtime_manager=None):
        self.registry = registry
        self.runtime_manager = runtime_manager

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
            if (
                session.profiling_type == "function"
                and session.project_path
                and self.runtime_manager is not None
            ):
                launch_config = config or {}
                process_args = launch_config.get("args", [])
                if not isinstance(process_args, list):
                    raise ValueError("Function profiler args must be a list")

                self.runtime_manager.launch_profiled_process(
                    session_id,
                    session.project_path,
                    process_args
                )
            else:
                profiler.start_profiling(session_id, config or {})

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
            external_function_session = (
                session.profiling_type == "function"
                and session.project_path
                and self.runtime_manager is not None
                and session_id in self.runtime_manager.profile_paths
            )

            if external_function_session:
                self.runtime_manager.stop_profiled_process(session_id)
                profiler_result = profiler.analyze_profile_file(
                    session_id,
                    self.runtime_manager.get_profile_path(session_id),
                    self.runtime_manager.get_profile_duration_ms(session_id)
                )
            else:
                stop_result = profiler.stop_profiling(session_id)

                if inspect.isawaitable(stop_result):
                    await stop_result

                profiler_result = profiler.get_results(session_id)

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
