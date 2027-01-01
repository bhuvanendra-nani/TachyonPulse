
from fastapi import FastAPI

from app.api.routes import router

app = FastAPI(
    title="TachyonPulse API",
    description="Zero-Overhead Production Async & Thread Profiler",
    version="1.0.0"
)


@app.get("/")
def root():
    return {
        "message": "Welcome to TachyonPulse"
    }


app.include_router(router, prefix="/api")
