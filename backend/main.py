from routers import auth, profile, github, skills, drives, audit, jobs, mock, outcomes, fairness, reports
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from config import FRONTEND_URL
from database import Base, engine
import models  # noqa: F401  (registers the tables)


Base.metadata.create_all(bind=engine)  # creates tables if missing

app = FastAPI(title="Placement Intelligence Platform")

app.add_middleware(
    CORSMiddleware,
    allow_origins=[FRONTEND_URL, "http://localhost:5173"],
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth.router)
app.include_router(profile.router)

app.include_router(github.router)

app.include_router(skills.router)

app.include_router(drives.router)

app.include_router(audit.router)
app.include_router(jobs.router)
app.include_router(mock.student_router)
app.include_router(mock.admin_router)
app.include_router(outcomes.router)
app.include_router(fairness.router)
app.include_router(reports.router)

@app.get("/api/health")
def health():
    return {"status": "ok", "message": "Backend is running"}


