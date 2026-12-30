import subprocess
import sys
from pathlib import Path


class RuntimeManager:

    def __init__(self):
        self.processes: dict[int, subprocess.Popen] = {}
        self.log_paths: dict[int, Path] = {}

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