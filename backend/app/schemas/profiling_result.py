
from typing import Any, Literal

from pydantic import BaseModel, Field


class ProfilingResultCreate(BaseModel):
    session_id: int
    profiler_type: Literal[
    "function",
    "async",
    "thread_resource"
]
    status: Literal["completed", "failed"]
    duration_ms: float = Field(ge=0)
    metrics: dict[str, Any] = Field(default_factory=dict)


class ProfilingResultResponse(ProfilingResultCreate):
    id: int
