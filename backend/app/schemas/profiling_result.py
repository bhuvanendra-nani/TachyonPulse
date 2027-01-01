from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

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
    model_config = ConfigDict(from_attributes=True)

    id: int
    created_at: datetime