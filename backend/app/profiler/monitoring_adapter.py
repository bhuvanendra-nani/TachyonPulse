from typing import Any

from app.monitoring import ResourceCollector


class ThreadResourceProfiler:

    def __init__(self) -> None:
        self.collector = ResourceCollector()

    def start_profiling(
        self,
        session_id: int,
        config: dict[str, Any]
    ) -> None:
        self.collector.start_profiling(session_id, config)

        if self.collector.get_session_status(session_id) != "running":
            raise RuntimeError(
                f"Thread resource profiler failed to start for session {session_id}"
            )

    def stop_profiling(self, session_id: int) -> None:
        self.collector.stop_profiling(session_id)

        result = self.collector.get_results(session_id)

        if result.get("status") != "completed":
            raise RuntimeError(
                f"Thread resource profiler failed to stop for session {session_id}"
            )

    def get_results(self, session_id: int) -> dict[str, Any]:
        return self.collector.get_results(session_id)
