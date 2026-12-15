"""Thread monitoring module using Python's threading API."""

from typing import Any


class ThreadMonitor:
    """Collects active thread counts and per-thread metadata."""

    def collect(self) -> dict[str, Any]:
        """Return a snapshot of current threads."""
        raise NotImplementedError