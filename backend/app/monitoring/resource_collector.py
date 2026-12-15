"""Coordinator for thread, CPU, and memory monitoring."""

from typing import Any


class ResourceCollector:
    """Aggregates thread and system resource metrics into a unified report."""

    def start(self, session_id: str) -> None:
        """Start monitoring for a profiling session."""
        raise NotImplementedError

    def stop(self) -> None:
        """Stop monitoring for the active session."""
        raise NotImplementedError

    def collect(self) -> dict[str, Any]:
        """Return a combined JSON-serializable metrics snapshot."""
        raise NotImplementedError