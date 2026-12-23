
from datetime import datetime, timezone
from typing import Any

from sqlalchemy import (
    DateTime,
    Float,
    ForeignKey,
    JSON,
    String
)
from sqlalchemy.orm import Mapped, mapped_column

from app.database.connection import Base


class ProfilingResult(Base):
    __tablename__ = "profiling_results"

    id: Mapped[int] = mapped_column(
        primary_key=True,
        index=True
    )

    session_id: Mapped[int] = mapped_column(
        ForeignKey("profiling_sessions.id"),
        nullable=False,
        index=True
    )

    profiler_type: Mapped[str] = mapped_column(
        String(30),
        nullable=False
    )

    status: Mapped[str] = mapped_column(
        String(30),
        nullable=False
    )

    duration_ms: Mapped[float] = mapped_column(
        Float,
        nullable=False
    )

    metrics: Mapped[dict[str, Any]] = mapped_column(
        JSON,
        nullable=False,
        default=dict
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime,
        default=lambda: datetime.now(timezone.utc).replace(tzinfo=None),
        nullable=False
    )
