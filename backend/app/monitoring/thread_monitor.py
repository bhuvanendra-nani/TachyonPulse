"""Thread monitoring module using Python's threading and psutil APIs."""

import os
import threading
from typing import Any

import psutil


class ThreadMonitor:
    """Collects active thread counts and per-thread metadata."""

    def __init__(self, pid: int | None = None) -> None:
        if pid is not None and (isinstance(pid, bool) or not isinstance(pid, int) or pid <= 0):
            raise ValueError("pid must be a positive integer or None")
        self._pid = pid
        if pid is not None and pid != os.getpid():
            self._process: psutil.Process | None = psutil.Process(pid)
        else:
            self._process = None

    def collect(self) -> dict[str, Any]:
        """Return a JSON-serializable snapshot of current or target-process threads."""
        if self._process is None:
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

        os_threads = self._process.threads()
        active_count = self._process.num_threads()
        threads_list: list[dict[str, Any]] = [
            {
                "thread_id": int(os_thread.id),
                "native_id": int(os_thread.id),
                "name": f"os-thread-{os_thread.id}",
                "is_alive": True,
                "is_daemon": False,
            }
            for os_thread in os_threads
        ]

        return {
            "active_thread_count": int(active_count),
            "total_threads": len(threads_list),
            "threads": threads_list,
        }
