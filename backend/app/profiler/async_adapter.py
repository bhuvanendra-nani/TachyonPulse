from typing import Any
import asyncio

from app.profiler.async_profiler import async_profiler as async_module


class AsyncProfilerAdapter:

    def start_profiling(
        self,
        session_id: int,
        config: dict[str, Any]
    ) -> None:
        async_module.start_profiling(str(session_id), config)

    def stop_profiling(self, session_id: int):
        return async_module.stop_profiling(str(session_id))

    def get_results(self, session_id: int) -> dict[str, Any]:
        return async_module.get_results(str(session_id))

    def register_task(
        self,
        session_id: int,
        task: asyncio.Task
    ) -> None:
        async_module.register_task(str(session_id), task)

    def cleanup_session(self, session_id: int) -> None:
        async_module.cleanup_session(str(session_id))
