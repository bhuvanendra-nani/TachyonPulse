from collections.abc import Awaitable
from typing import Any, Protocol


class Profiler(Protocol):

    def start_profiling(
        self,
        session_id: str,
        config: dict[str, Any]
    ) -> None:
        ...

    def stop_profiling(
        self,
        session_id: str
    ) -> None | Awaitable[None]:
        ...

    def get_results(
        self,
        session_id: str
    ) -> dict[str, Any]:
        ...
