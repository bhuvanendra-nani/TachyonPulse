"""Process-level CPU monitoring module using psutil."""

from typing import Any


class CPUMonitor:
    """Collects process-level CPU utilization metrics."""

    def start(self) -> None:
        """Prime baseline CPU measurement."""
        raise NotImplementedError

    def collect(self) -> dict[str, Any]:
        """Return current process-level CPU metrics."""
        raise NotImplementedError