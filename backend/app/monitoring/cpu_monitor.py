"""Process-level CPU monitoring module using psutil."""

from typing import Any

import psutil


class CPUMonitor:
    """Collects process-level CPU utilization metrics."""

    def __init__(self, pid: int | None = None) -> None:
        if pid is not None and (isinstance(pid, bool) or not isinstance(pid, int) or pid <= 0):
            raise ValueError("pid must be a positive integer or None")
        self._pid = pid
        self._process = psutil.Process(pid) if pid is not None else psutil.Process()
        self._cpu_count = psutil.cpu_count(logical=True) or 1

    def start(self) -> None:
        """Prime baseline CPU measurement."""
        self._process.cpu_percent(interval=None)

    def collect(self) -> dict[str, Any]:
        """Return current process-level CPU metrics (normalized and raw)."""
        raw_cpu = float(self._process.cpu_percent(interval=None))
        normalized_cpu = min(100.0, max(0.0, raw_cpu / self._cpu_count))

        return {
            "process_cpu_percent": round(normalized_cpu, 2),
            "raw_cpu_percent": round(raw_cpu, 2),
        }
