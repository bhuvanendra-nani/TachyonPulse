
from app.profiler.contracts import Profiler


class ProfilerRegistry:

    def __init__(self):
        self._profilers: dict[str, Profiler] = {}

    def register(
        self,
        profiler_type: str,
        profiler: Profiler
    ) -> None:
        if profiler_type in self._profilers:
            raise ValueError(
                f"Profiler '{profiler_type}' is already registered"
            )

        self._profilers[profiler_type] = profiler

    def get(self, profiler_type: str) -> Profiler:
        profiler = self._profilers.get(profiler_type)

        if profiler is None:
            raise ValueError(
                f"Profiler '{profiler_type}' is not registered"
            )

        return profiler

    def list_profilers(self) -> list[str]:
        return list(self._profilers.keys())
