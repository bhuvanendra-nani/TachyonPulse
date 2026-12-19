"""Benchmark baseline vs monitored execution overhead for thread_resource monitoring."""

import concurrent.futures
import statistics
import sys
import time
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parent.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.monitoring import get_results, start_profiling, stop_profiling


def _run_workload(workers: int = 4, iterations: int = 50_000) -> int:
    def task(n: int) -> int:
        total = 0
        for i in range(n):
            total += i * i
        return total

    with concurrent.futures.ThreadPoolExecutor(max_workers=workers) as executor:
        futures = [executor.submit(task, iterations) for _ in range(workers)]
        return sum(future.result() for future in futures)


def main(trials: int = 10) -> None:
    # Warm-up run.
    _run_workload()

    baseline_ms: list[float] = []
    monitored_ms: list[float] = []

    for idx in range(trials):
        t0 = time.perf_counter()
        _run_workload()
        baseline_ms.append((time.perf_counter() - t0) * 1000.0)

        session_id = f"bench-{idx}"
        t1 = time.perf_counter()
        start_profiling(session_id)
        _run_workload()
        stop_profiling(session_id)
        result = get_results(session_id)
        monitored_ms.append((time.perf_counter() - t1) * 1000.0)
        if result["status"] != "completed":
            raise RuntimeError(f"Benchmark session {session_id} failed")

    avg_baseline = statistics.mean(baseline_ms)
    avg_monitored = statistics.mean(monitored_ms)
    overhead_ms = avg_monitored - avg_baseline
    overhead_pct = (overhead_ms / avg_baseline * 100.0) if avg_baseline > 0 else 0.0

    print(
        f"[TACHYON-M3-GATE] trials={trials} "
        f"baseline_ms={avg_baseline:.2f} "
        f"monitored_ms={avg_monitored:.2f} "
        f"overhead_ms={overhead_ms:.2f} "
        f"overhead_pct={overhead_pct:.2f}%"
    )


if __name__ == "__main__":
    main()
