
from sqlalchemy.orm import Session

from app.schemas.profiling_result import ProfilingResultCreate
from app.repositories import profiling_result_repository


def save_profiling_result(
    db: Session,
    result_data: ProfilingResultCreate
):
    return profiling_result_repository.create_result(
        db,
        result_data
    )


def fetch_all_results(db: Session):
    return profiling_result_repository.get_all_results(db)


def fetch_session_results(db: Session, session_id: int):
    return profiling_result_repository.get_results_by_session(
        db,
        session_id
    )
