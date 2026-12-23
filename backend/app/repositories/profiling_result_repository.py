
from sqlalchemy.orm import Session

from app.models.profiling_result import ProfilingResult
from app.schemas.profiling_result import ProfilingResultCreate


def create_result(db: Session, result_data: ProfilingResultCreate):
    new_result = ProfilingResult(
        session_id=result_data.session_id,
        profiler_type=result_data.profiler_type,
        status=result_data.status,
        duration_ms=result_data.duration_ms,
        metrics=result_data.metrics
    )

    db.add(new_result)
    db.commit()
    db.refresh(new_result)

    return new_result


def get_all_results(db: Session):
    return db.query(ProfilingResult).order_by(
        ProfilingResult.id.desc()
    ).all()


def get_results_by_session(db: Session, session_id: int):
    return db.query(ProfilingResult).filter(
        ProfilingResult.session_id == session_id
    ).all()
