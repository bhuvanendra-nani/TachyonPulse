from app.profiler.registry import ProfilerRegistry
from app.services.session_service import SessionService
from app.profiler.monitoring_adapter import ThreadResourceProfiler
from app.profiler.function_profiler import FunctionProfiler
from app.profiler.async_adapter import AsyncProfilerAdapter
from app.runtime.runtime_manager import RuntimeManager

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



profiler_registry.register("async", AsyncProfilerAdapter())

runtime_manager = RuntimeManager()

session_service = SessionService(profiler_registry, runtime_manager)