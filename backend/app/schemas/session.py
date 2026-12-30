
from datetime import datetime
from pydantic import BaseModel, ConfigDict, Field


class SessionCreate(BaseModel):
    project_name: str = Field(min_length=1, max_length=100)
    profiling_type: str = Field(min_length=1, max_length=50)
    project_path: str | None = Field(default=None, max_length=500)

class SessionResponse(BaseModel):
    id: int
    project_name: str
    profiling_type: str
    project_path: str | None
    status: str
    started_at: datetime
    ended_at: datetime | None
    model_config = ConfigDict(from_attributes=True)


class SessionStartRequest(BaseModel):
    config: dict = Field(default_factory=dict)
