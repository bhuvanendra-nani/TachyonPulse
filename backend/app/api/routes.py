# ruff: noqa: B008

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.database.connection import get_db
from app.repositories import session_repository
from app.schemas.profiling_result import ProfilingResultCreate, ProfilingResultResponse
from app.schemas.session import SessionCreate, SessionResponse
from app.services import profiling_result_service

router = APIRouter()


@router.get("/health")
def health_check():
    return {
        "status": "healthy",
        "project": "TachyonPulse"
    }


@router.get("/status")
def get_status():
    return {
        "message": "TachyonPulse backend is running"
    }


@router.post("/sessions", response_model=SessionResponse)
def create_profiling_session(
    session_data: SessionCreate,
    db: Session = Depends(get_db)
):
    return session_repository.create_session(db, session_data)


@router.get("/sessions", response_model=list[SessionResponse])
def get_profiling_sessions(db: Session = Depends(get_db)):
    return session_repository.get_all_sessions(db)


@router.get("/sessions/{session_id}", response_model=SessionResponse)
def get_profiling_session(
    session_id: int,
    db: Session = Depends(get_db)
):
    session = session_repository.get_session_by_id(db, session_id)

    if session is None:
        raise HTTPException(
            status_code=404,
            detail="Profiling session not found"
        )

    return session
@router.post("/results", response_model=ProfilingResultResponse)
def create_profiling_result(
    result_data: ProfilingResultCreate,
    db: Session = Depends(get_db)
):
    session = session_repository.get_session_by_id(
        db,
        result_data.session_id
    )

    if session is None:
        raise HTTPException(
            status_code=404,
            detail="Profiling session not found"
        )

    return profiling_result_service.save_profiling_result(
        db,
        result_data
    )


@router.get("/results", response_model=list[ProfilingResultResponse])
def get_profiling_results(db: Session = Depends(get_db)):
    return profiling_result_service.fetch_all_results(db)


@router.get(
    "/sessions/{session_id}/results",
    response_model=list[ProfilingResultResponse]
)
def get_session_profiling_results(
    session_id: int,
    db: Session = Depends(get_db)
):
    session = session_repository.get_session_by_id(db, session_id)

    if session is None:
        raise HTTPException(
            status_code=404,
            detail="Profiling session not found"
        )

    return profiling_result_service.fetch_session_results(
        db,
        session_id
    )