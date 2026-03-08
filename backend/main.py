"""
InterviewX — Real-Time AI Avatar Interview System
FastAPI Backend Entry Point
"""
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from contextlib import asynccontextmanager
import uvicorn

from utils.database import init_db, init_redis
from api.interviews import router as interviews_router
from api.analysis import router as analysis_router
from api.reports import router as reports_router


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Startup
    await init_db()
    await init_redis()
    print("✅ InterviewX backend started")
    yield
    # Shutdown
    print("🛑 InterviewX backend shutting down")


app = FastAPI(
    title="InterviewX API",
    description="Real-Time AI Avatar Interview System — AureetureAI × Technex'26",
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://localhost:3000"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(interviews_router, prefix="/api/interviews", tags=["Interviews"])
app.include_router(analysis_router,  prefix="/api/analysis",   tags=["Analysis"])
app.include_router(reports_router,   prefix="/api/reports",    tags=["Reports"])


@app.get("/health")
async def health():
    return {"status": "ok", "service": "InterviewX"}


if __name__ == "__main__":
    uvicorn.run("main:app", host="0.0.0.0", port=8000, reload=True)
