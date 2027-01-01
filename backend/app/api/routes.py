from pathlib import Path
from uuid import uuid4

from fastapi import APIRouter, Depends, HTTPException, UploadFile, File
from app.schemas.session import SessionStartRequest
from app.profiler.runtime import session_service

from app.services.session_service import (
    SessionNotFoundError,
    SessionConflictError,
    ProfilerUnavailableError
)

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from app.schemas.profiling_result import (
    ProfilingResultCreate,
    ProfilingResultResponse
)
from app.services import profiling_result_service

from app.database.connection import get_db
from app.schemas.session import SessionCreate, SessionResponse
from app.repositories import session_repository

router = APIRouter()
@router.post("/scripts/upload")
async def upload_python_script(file: UploadFile = File(...)):
    if not file.filename:
        raise HTTPException(
            status_code=400,
            detail="No file selected"
        )

    if Path(file.filename).suffix.lower() != ".py":
        raise HTTPException(
            status_code=400,
            detail="Only Python (.py) files are supported"
        )

    upload_directory = Path(__file__).resolve().parents[2] / "uploads"
    upload_directory.mkdir(parents=True, exist_ok=True)

    stored_filename = f"{uuid4().hex}.py"
    destination = upload_directory / stored_filename

    max_file_size = 10 * 1024 * 1024
    total_size = 0

    try:
        with destination.open("wb") as output:
            while chunk := await file.read(1024 * 1024):
                total_size += len(chunk)

                if total_size > max_file_size:
                    raise HTTPException(
                        status_code=413,
                        detail="File size must not exceed 10 MB"
                    )

                output.write(chunk)

        if total_size == 0:
            raise HTTPException(
                status_code=400,
                detail="Uploaded file is empty"
            )

    except Exception:
        destination.unlink(missing_ok=True)
        raise

    finally:
        await file.close()

    return {
        "filename": file.filename,
        "stored_filename": stored_filename,
        "project_path": str(destination.resolve())
    }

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

@router.post("/sessions/{session_id}/start", response_model=SessionResponse)
async def start_profiling_session(
    session_id: int,
    request: SessionStartRequest,
    db: Session = Depends(get_db)
):
    try:
        return await session_service.start_session(
            db, session_id, request.config
        )
    except SessionNotFoundError as error:
        raise HTTPException(status_code=404, detail=str(error))
    except SessionConflictError as error:
        raise HTTPException(status_code=409, detail=str(error))
    except ProfilerUnavailableError as error:
        raise HTTPException(status_code=503, detail=str(error))


@router.post("/sessions/{session_id}/stop", response_model=SessionResponse)
async def stop_profiling_session(
    session_id: int,
    db: Session = Depends(get_db)
):
    try:
        return await session_service.stop_session(db, session_id)
    except SessionNotFoundError as error:
        raise HTTPException(status_code=404, detail=str(error))
    except SessionConflictError as error:
        raise HTTPException(status_code=409, detail=str(error))
    except ProfilerUnavailableError as error:
        raise HTTPException(status_code=503, detail=str(error))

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