import signal
import subprocess
import sys
import time

from pathlib import Path


class RuntimeManager:

    def __init__(self):
        self.processes: dict[int, subprocess.Popen] = {}
        self.log_paths: dict[int, Path] = {}
        self.profile_paths: dict[int, Path] = {}
        self.profile_started_at: dict[int, float] = {}

    def validate_script(self, script_path: str) -> Path:
        path = Path(script_path).resolve()

        if not path.exists():
            raise FileNotFoundError(f"Python file not found: {path}")

        if not path.is_file():
            raise ValueError("The provided path is not a file")

        if path.suffix.lower() != ".py":
            raise ValueError("Only Python files are supported")

        return path

    def launch_process(self, session_id: int, script_path: str) -> int:
        path = self.validate_script(script_path)

        existing_process = self.processes.get(session_id)

        if existing_process and existing_process.poll() is None:
            raise RuntimeError(
              f"Session {session_id} already has a running process"
            )

        log_directory = Path(__file__).resolve().parents[2] / "runtime_logs"
        log_directory.mkdir(parents=True, exist_ok=True)

        log_path = log_directory / f"session_{session_id}.log"

        with open(log_path, "ab") as log_file:
            process = subprocess.Popen(
               [sys.executable, str(path)],
               cwd=str(path.parent),
               stdout=log_file,
               stderr=subprocess.STDOUT
            )

        self.processes[session_id] = process
        self.log_paths[session_id] = log_path

        return process.pid
    
    
    def launch_profiled_process(
        self,
        session_id: int,
        script_path: str,
        args: list[str] | None = None
    ) -> int:
        path = self.validate_script(script_path)

        existing_process = self.processes.get(session_id)
        if existing_process and existing_process.poll() is None:
            raise RuntimeError(
                f"Session {session_id} already has a running process"
            )

        runtime_directory = Path(__file__).resolve().parent
        runner_path = runtime_directory / "profile_runner.py"

        profile_directory = runtime_directory.parent.parent / "runtime_profiles"
        profile_directory.mkdir(parents=True, exist_ok=True)
        profile_path = profile_directory / f"session_{session_id}.prof"

        log_directory = runtime_directory.parent.parent / "runtime_logs"
        log_directory.mkdir(parents=True, exist_ok=True)
        log_path = log_directory / f"session_{session_id}.log"

        command = [
            sys.executable,
            str(runner_path),
            str(path),
            str(profile_path),
            *(args or [])
        ]

        creation_flags = (
            subprocess.CREATE_NEW_PROCESS_GROUP
            if sys.platform == "win32"
            else 0
        )

        with open(log_path, "ab") as log_file:
            process = subprocess.Popen(
                command,
                cwd=str(path.parent),
                stdout=log_file,
                stderr=subprocess.STDOUT,
                creationflags=creation_flags
            )

        self.processes[session_id] = process
        self.log_paths[session_id] = log_path
        self.profile_paths[session_id] = profile_path
        self.profile_started_at[session_id] = time.perf_counter()

        return process.pid

    def stop_profiled_process(self, session_id: int) -> int:
        process = self.processes.get(session_id)
        if process is None:
            raise ValueError(f"No process found for session {session_id}")

        if process.poll() is not None:
            return process.returncode

        try:
            if sys.platform == "win32":
                process.send_signal(signal.CTRL_BREAK_EVENT)
            else:
                process.send_signal(signal.SIGINT)

            return process.wait(timeout=10)
        except subprocess.TimeoutExpired:
            process.kill()
            return process.wait()

    def get_profile_duration_ms(self, session_id: int) -> float:
        started_at = self.profile_started_at.get(session_id)
        if started_at is None:
            raise ValueError(f"No profiling start time for session {session_id}")
        return round((time.perf_counter() - started_at) * 1000, 3)

    def get_profile_path(self, session_id: int) -> Path:
        profile_path = self.profile_paths.get(session_id)
        if profile_path is None:
            raise ValueError(f"No profile file found for session {session_id}")
        return profile_path

    def is_running(self, session_id: int) -> bool:
        process = self.processes.get(session_id)

        if process is None:
            return False

        return process.poll() is None
    def stop_process(self, session_id: int) -> int:
        process = self.processes.get(session_id)

        if process is None:
           raise ValueError(f"No process found for session {session_id}")

        if process.poll() is not None:
           return process.returncode

        process.terminate()

        try:
           return process.wait(timeout=5)
        except subprocess.TimeoutExpired:
           process.kill()
           return process.wait()
       
    def get_logs(self, session_id: int) -> str:
        log_path = self.log_paths.get(session_id)

        if log_path is None:
           raise ValueError(
               f"No log file found for session {session_id}"
           )

        if not log_path.exists():
            return ""

        return log_path.read_text(
            encoding="utf-8",
            errors="replace"
        )
    
    
    def get_process_status(self, session_id: int) -> dict:
        process = self.processes.get(session_id)

        if process is None:
           raise ValueError(
              f"No process found for session {session_id}"
           )

        return {
           "session_id": session_id,
           "pid": process.pid,
           "is_running": process.poll() is None,
           "exit_code": process.poll(),
           "log_path": str(self.log_paths.get(session_id))
        }