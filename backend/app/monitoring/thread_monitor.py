"""Thread monitoring module using Python's threading API."""

import threading
from typing import Any


class ThreadMonitor:
    """Collects active thread counts and per-thread metadata."""

    def collect(self) -> dict[str, Any]:
        """Return a JSON-serializable snapshot of current threads."""
        thread_list = threading.enumerate()
        threads: list[dict[str, Any]] = [
            {
                "thread_id": thread.ident,
                "native_id": thread.native_id,
                "name": thread.name,
                "is_alive": thread.is_alive(),
                "is_daemon": thread.daemon,
            }
            for thread in thread_list
        ]

        return {
            "active_thread_count": threading.active_count(),
            "total_threads": len(thread_list),
            "threads": threads,
        }
