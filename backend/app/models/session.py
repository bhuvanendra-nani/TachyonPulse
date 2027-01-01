from datetime import UTC, datetime

from sqlalchemy import DateTime, String
from sqlalchemy.orm import Mapped, mapped_column

from app.database.connection import Base


class ProfilingSession(Base):
    __tablename__ = "profiling_sessions"

    id: Mapped[int] = mapped_column(primary_key=True, index=True)

    project_name: Mapped[str] = mapped_column(
        String(100),
        nullable=False
    )

    profiling_type: Mapped[str] = mapped_column(
        String(50),
        nullable=False
    )

    status: Mapped[str] = mapped_column(
        String(30),
        default="pending"
    )

    started_at: Mapped[datetime] = mapped_column(
        DateTime,
        default=lambda: datetime.now(UTC).replace(tzinfo=None)
    )

    ended_at: Mapped[datetime | None] = mapped_column(
        DateTime,
        nullable=True
    )
