
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.core.config import settings
from app.database.connection import Base, engine
import app.models

from app.api.auth import router as auth_router
from app.api.jobs import router as jobs_router
from app.api.predictions import router as predictions_router
from app.api.admin import router as admin_router


app = FastAPI(
    title="AI-Based Fake Job Detection System",
    description="API for detecting fake jobs and internships",
    version="1.0.0"
)


# --------------------------------------------------
# DATABASE INITIALIZATION
# --------------------------------------------------

@app.on_event("startup")
def create_database_tables():
    Base.metadata.create_all(bind=engine)


# --------------------------------------------------
# CORS CONFIGURATION
# --------------------------------------------------

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# --------------------------------------------------
# REGISTER API ROUTERS
# --------------------------------------------------

app.include_router(auth_router)
app.include_router(jobs_router)
app.include_router(predictions_router)
app.include_router(admin_router)


# --------------------------------------------------
# HOME ENDPOINT
# --------------------------------------------------

@app.get("/")
def home():
    return {
        "message": "AI Fake Job Detection API is running",
        "status": "success"
    }


# --------------------------------------------------
# HEALTH ENDPOINT
# --------------------------------------------------

@app.get("/health")
def health_check():
    return {
        "status": "healthy",
        "database": "configured"
    }
