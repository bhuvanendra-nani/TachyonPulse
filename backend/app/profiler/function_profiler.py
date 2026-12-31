from pathlib import Path

import cProfile
import pstats
import threading
import time
from typing import Any


class FunctionProfiler:
    """Profiles Python function execution using cProfile."""

    def __init__(self):
        self._sessions: dict[int, dict[str, Any]] = {}
        self._active_threads: dict[int, int] = {}
        self._lock = threading.RLock()

    def start_profiling(
        self,
        session_id: int,
        config: dict[str, Any]
    ) -> None:
        if type(session_id) is not int:
            raise TypeError("session_id must be an integer")

        if not isinstance(config, dict):
            raise TypeError("config must be a dictionary")

        thread_id = threading.get_ident()

        with self._lock:
            if session_id in self._sessions:
                raise ValueError(f"Session {session_id} already exists")

            if thread_id in self._active_threads:
                raise RuntimeError(
                    "Another function profiling session is already "
                    "active on this thread"
                )

            profiler = cProfile.Profile()
            profiler.enable()

            self._sessions[session_id] = {
                "profiler": profiler,
                "thread_id": thread_id,
                "started_at": time.perf_counter(),
                "duration_ms": None,
                "status": "running",
                "config": dict(config),
                "functions": [],
            }

            self._active_threads[thread_id] = session_id

    def stop_profiling(self, session_id: int) -> None:
        with self._lock:
            state = self._sessions.get(session_id)

            if state is None:
                raise KeyError(f"Unknown session: {session_id}")

            if state["status"] != "running":
                raise RuntimeError("Session is not running")

            thread_id = threading.get_ident()

            if state["thread_id"] != thread_id:
                raise RuntimeError(
                    "Profiling must be stopped on the thread "
                    "where it was started"
                )

            try:
                state["profiler"].disable()

                state["duration_ms"] = round(
                    (time.perf_counter() - state["started_at"]) * 1000,
                    3
                )

                stats = pstats.Stats(state["profiler"])
                functions = []

                for (filename, line_number, function_name), values in stats.stats.items():
                    primitive_calls, total_calls, self_time, cumulative_time, _ = values

                    functions.append({
                        "function_name": function_name,
                        "filename": filename,
                        "line_number": line_number,
                        "primitive_calls": primitive_calls,
                        "call_count": total_calls,
                        "self_time_seconds": round(self_time, 6),
                        "total_time_seconds": round(cumulative_time, 6),
                        "average_time_ms": round(
                            cumulative_time / total_calls * 1000, 6
                        ) if total_calls else 0,
                    })

                functions.sort(
                    key=lambda item: item["total_time_seconds"],
                    reverse=True
                )

                state["functions"] = functions
                state["status"] = "completed"

            except Exception:
                state["status"] = "failed"
                raise

            finally:
                self._active_threads.pop(thread_id, None)

    def analyze_profile_file(
        self,
        session_id: int,
        profile_path: str | Path,
        duration_ms: float,
        config: dict[str, Any] | None = None
    ) -> dict[str, Any]:
        profile_file = Path(profile_path)

        if not profile_file.is_file():
            raise FileNotFoundError(
                f"Profile output not found: {profile_file}"
            )

        stats = pstats.Stats(str(profile_file))
        functions = []

        for (filename, line_number, function_name), values in stats.stats.items():
            primitive_calls, total_calls, self_time, cumulative_time, _ = values

            functions.append({
                "function_name": function_name,
                "filename": filename,
                "line_number": line_number,
                "primitive_calls": primitive_calls,
                "call_count": total_calls,
                "self_time_seconds": round(self_time, 6),
                "total_time_seconds": round(cumulative_time, 6),
                "average_time_ms": round(
                    cumulative_time / total_calls * 1000, 6
                ) if total_calls else 0,
            })

        functions.sort(
            key=lambda item: item["total_time_seconds"],
            reverse=True
        )

        threshold_ms = float(
            (config or {}).get("slow_function_threshold_ms", 100)
        )
        slow_functions = [
            function for function in functions
            if function["total_time_seconds"] * 1000 >= threshold_ms
        ]

        return {
            "session_id": session_id,
            "profiler_type": "function",
            "status": "completed",
            "duration_ms": round(float(duration_ms), 3),
            "metrics": {
                "total_functions": len(functions),
                "total_calls": sum(
                    function["call_count"] for function in functions
                ),
                "slow_function_count": len(slow_functions),
                "slow_function_threshold_ms": threshold_ms,
                "functions": functions,
                "slow_functions": slow_functions,
            },
        }

    def get_results(self, session_id: int) -> dict[str, Any]:
        with self._lock:
            state = self._sessions.get(session_id)

            if state is None:
                raise KeyError(f"Unknown session: {session_id}")

            if state["status"] != "completed":
                raise RuntimeError("Profiling session has not completed")

            functions = state["functions"]

            threshold_ms = float(
                state["config"].get("slow_function_threshold_ms", 100)
            )

            slow_functions = [
                function for function in functions
                if function["total_time_seconds"] * 1000 >= threshold_ms
            ]

            return {
                "session_id": session_id,
                "profiler_type": "function",
                "status": "completed",
                "duration_ms": state["duration_ms"],
                "metrics": {
                    "total_functions": len(functions),
                    "total_calls": sum(
                        function["call_count"] for function in functions
                    ),
                    "slow_function_count": len(slow_functions),
                    "slow_function_threshold_ms": threshold_ms,
                    "functions": functions,
                    "slow_functions": slow_functions,
                },
            }
