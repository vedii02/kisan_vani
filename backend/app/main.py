"""
Kisan AI - Voice-based Farmer Assistant
Main FastAPI application entry point
"""
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from app.database import Base, engine
from app.routers import voice, pdf, admin
import os
from dotenv import load_dotenv
from pathlib import Path

# Load environment variables from .env file
env_path = Path(__file__).parent.parent / ".env"
load_dotenv(dotenv_path=env_path)
BASE_URL = os.getenv("BASE_URL")

# Create tables if they don't exist (before Alembic setup)
# Base.metadata.create_all(bind=engine)

app = FastAPI(
    title="Kisan AI",
    description="Voice-based AI assistant for farmers",
    version="1.0.0",
)

# Enable CORS for frontend
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Include routers
app.include_router(voice.router)
app.include_router(pdf.router)
app.include_router(admin.router)


@app.get("/")
def read_root():
    """Health check endpoint"""
    return {
        "service": "Kisan AI",
        "status": "running",
        "version": "1.0.0",
    }


@app.get("/health")
def health():
    """Health check for monitoring"""
    return {"status": "healthy"}


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(
        "app.main:app",
        host="0.0.0.0",
        port=8002,
        reload=True,
    )
