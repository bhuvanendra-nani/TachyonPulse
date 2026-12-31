import cProfile
import runpy
import signal
import sys
from pathlib import Path


def main() -> int:
    if len(sys.argv) < 3:
        raise SystemExit("Usage: profile_runner.py <script_path> <profile_path>")

    script_path = Path(sys.argv[1]).resolve()
    profile_path = Path(sys.argv[2]).resolve()

    if not script_path.is_file():
        raise FileNotFoundError(f"Target script not found: {script_path}")

    profile_path.parent.mkdir(parents=True, exist_ok=True)

    profiler = cProfile.Profile()

    def handle_stop_signal(signum, frame):
        raise KeyboardInterrupt

    stop_signal = getattr(signal, "SIGBREAK", signal.SIGINT)
    signal.signal(stop_signal, handle_stop_signal)

    sys.path.insert(0, str(script_path.parent))
    sys.argv = [str(script_path), *sys.argv[3:]]

    try:
        profiler.enable()
        try:
            runpy.run_path(str(script_path), run_name="__main__")
        except KeyboardInterrupt:
            pass
    finally:
        profiler.disable()
        profiler.dump_stats(str(profile_path))

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
