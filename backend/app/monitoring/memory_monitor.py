"""Process-level memory monitoring module using psutil."""

from typing import Any

import psutil


class MemoryMonitor:
    """Collects process-level memory utilization metrics."""

    def __init__(self, pid: int | None = None) -> None:
        self._process = psutil.Process(pid)

    def collect(self) -> dict[str, Any]:
        """Return current process-level memory metrics."""
        memory_info = self._process.memory_info()
        memory_percent = float(self._process.memory_percent())

        return {
            "rss_bytes": int(memory_info.rss),
            "vms_bytes": int(memory_info.vms),
            "memory_percent": round(memory_percent, 2),
        }
