
from datetime import datetime, timezone

from sqlalchemy.orm import Session

from app.models.session import ProfilingSession
from app.schemas.session import SessionCreate


def create_session(db: Session, session_data: SessionCreate):
    new_session = ProfilingSession(
        project_name=session_data.project_name,
        profiling_type=session_data.profiling_type,
        project_path=session_data.project_path,
        status="pending"
    )

    db.add(new_session)
    db.commit()
    db.refresh(new_session)

    return new_session


def get_all_sessions(db: Session):
    return db.query(ProfilingSession).order_by(
        ProfilingSession.id.desc()
    ).all()


def get_session_by_id(db: Session, session_id: int):
    return db.query(ProfilingSession).filter(
        ProfilingSession.id == session_id
    ).first()


def update_session_status(
    db: Session,
    session_id: int,
    status: str
):
    session = get_session_by_id(db, session_id)

    if session is None:
        return None

    session.status = status

    if status in ("completed", "failed"):
        session.ended_at = datetime.now(timezone.utc).replace(
            tzinfo=None
        )

    db.commit()
    db.refresh(session)

    return session
