from app.profiler.registry import ProfilerRegistry
from app.services.session_service import SessionService
from app.profiler.monitoring_adapter import ThreadResourceProfiler


profiler_registry = ProfilerRegistry()

# Register Member 3's CPU, memory and thread monitoring engine.
profiler_registry.register(
    "thread_resource",
    ThreadResourceProfiler()
)

session_service = SessionService(profiler_registry)