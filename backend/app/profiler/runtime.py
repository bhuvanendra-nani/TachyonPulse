from app.profiler.registry import ProfilerRegistry
from app.services.session_service import SessionService


profiler_registry = ProfilerRegistry()

session_service = SessionService(profiler_registry)