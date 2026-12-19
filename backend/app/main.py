
from fastapi import FastAPI
from app.api.routes import router
from fastapi.middleware.cors import CORSMiddleware 
app = FastAPI(
    title="TachyonPulse API",
    description="Zero-Overhead Production Async & Thread Profiler",
    version="1.0.0"
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://127.0.0.1:5173",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

@app.get("/")
def root():
    return {
        "message": "Welcome to TachyonPulse"
    }


app.include_router(router, prefix="/api")
