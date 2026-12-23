from app.profiler.registry import ProfilerRegistry
from app.services.session_service import SessionService
from app.profiler.monitoring_adapter import ThreadResourceProfiler
from app.profiler.function_profiler import FunctionProfiler

profiler_registry = ProfilerRegistry()

# Member 1: Function Profiler
profiler_registry.register(
    "function",
    FunctionProfiler()
)

# Member 3: Thread and Resource Profiler
profiler_registry.register(
    "thread_resource",
    ThreadResourceProfiler()
)

session_service = SessionService(profiler_registry)