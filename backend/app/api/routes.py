
from fastapi import APIRouter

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
