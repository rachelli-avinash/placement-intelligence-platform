from collections import Counter
from datetime import datetime, timezone
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select, func
from sqlalchemy.orm import Session

from auditlog import log_event
from database import get_db
from deps import require_role
from gap import match_job
from jd_ai import extract_skills, clean_skills, build_path_items
from models import User, Skill, JobProfile, LearningPath

router = APIRouter(prefix="/api", tags=["jobs"])
officer_only = require_role("officer")
student_only = require_role("student")

ALERT_JOBS_PCT = 30      # asked in at least this % of approved jobs...
ALERT_COHORT_PCT = 25    # ...but verified in fewer than this % of students
MAX_PATH_SKILLS = 6


class JobIn(BaseModel):
    company_name: str = Field(min_length=2, max_length=200)
    role_title: str = Field(min_length=2, max_length=200)
    jd_text: str = Field(min_length=30, max_length=8000)


class SkillReq(BaseModel):
    name: str = Field(min_length=1, max_length=60)
    importance: Literal["must", "nice"] = "must"


class JobSkillsIn(BaseModel):
    required_skills: list[SkillReq] = Field(max_length=25)


def now():
    return datetime.now(timezone.utc)


def job_dict(j: JobProfile):
    return {
        "id": j.id, "company_name": j.company_name, "role_title": j.role_title, "status": j.status,
        "required_skills": j.required_skills, "extracted_by": j.extracted_by, "created_at": j.created_at,
    }


def get_job(db: Session, job_id: int, college_id: int, approved_only=False) -> JobProfile:
    query = select(JobProfile).where(JobProfile.id == job_id, JobProfile.college_id == college_id)
    if approved_only:
        query = query.where(JobProfile.status == "approved")
    job = db.scalar(query)
    if not job:
        raise HTTPException(404, "Job not found")
    return job


def skill_states(db: Session, user: User) -> dict:
    return {n.lower(): s for n, s in db.execute(select(Skill.name, Skill.state).where(Skill.user_id == user.id))}


# ---------- officer ----------
@router.post("/jobs", status_code=201)
def create_job(data: JobIn, officer: User = Depends(officer_only), db: Session = Depends(get_db)):
    skills, method = extract_skills(data.jd_text)
    job = JobProfile(
        college_id=officer.college_id, company_name=data.company_name.strip(), role_title=data.role_title.strip(),
        jd_text=data.jd_text.strip(), required_skills=skills, status="draft", extracted_by=method,
        created_by=officer.id, created_at=now(),
    )
    db.add(job)
    db.flush()
    how = "AI" if method == "ai" else "keyword rules"
    log_event(db, college_id=officer.college_id, action="jd.extracted",
              summary=f"Job description for {job.company_name} analysed by {how}: {len(skills)} skills found; awaiting officer approval",
              actor=officer, actor_type="agent", agent_name="Job analysis agent",
              entity_type="job_profile", entity_id=job.id,
              details={"method": method, "skills": [s["name"] for s in skills]})
    db.commit()
    db.refresh(job)
    return job_dict(job)


@router.get("/jobs")
def list_jobs(officer: User = Depends(officer_only), db: Session = Depends(get_db)):
    rows = db.scalars(select(JobProfile).where(JobProfile.college_id == officer.college_id)
                      .order_by(JobProfile.created_at.desc())).all()
    return [job_dict(j) for j in rows]


@router.put("/jobs/{job_id}/skills")
def edit_skills(job_id: int, data: JobSkillsIn, officer: User = Depends(officer_only), db: Session = Depends(get_db)):
    job = get_job(db, job_id, officer.college_id)
    before = [s["name"] for s in job.required_skills]
    job.required_skills = clean_skills([s.model_dump() for s in data.required_skills])
    job.status, job.approved_at = "draft", None  # any edit needs a fresh approval
    log_event(db, college_id=job.college_id, action="jd.skills_edited",
              summary=f"Required skills edited for {job.company_name}; approval needed again",
              actor=officer, entity_type="job_profile", entity_id=job.id,
              details={"before": before, "after": [s["name"] for s in job.required_skills]})
    db.commit()
    return job_dict(job)


@router.post("/jobs/{job_id}/approve")
def approve_job(job_id: int, officer: User = Depends(officer_only), db: Session = Depends(get_db)):
    job = get_job(db, job_id, officer.college_id)
    if not job.required_skills:
        raise HTTPException(400, "Add at least one required skill before approving")
    job.status, job.approved_at = "approved", now()
    log_event(db, college_id=job.college_id, action="jd.approved",
              summary=f"Job approved and visible to students: {job.company_name} - {job.role_title}",
              actor=officer, entity_type="job_profile", entity_id=job.id,
              details={"skills": [s["name"] for s in job.required_skills]})
    db.commit()
    return job_dict(job)


@router.get("/demand")
def demand(officer: User = Depends(officer_only), db: Session = Depends(get_db)):
    jobs = db.scalars(select(JobProfile).where(
        JobProfile.college_id == officer.college_id, JobProfile.status == "approved")).all()
    n_students = db.scalar(select(func.count()).select_from(User).where(
        User.college_id == officer.college_id, User.role == "student")) or 0

    asked, names = Counter(), {}
    for j in jobs:
        for s in j.required_skills:
            key = s["name"].lower()
            asked[key] += 1
            names[key] = s["name"]

    verified, linked = {}, {}
    for key, state, n in db.execute(
        select(func.lower(Skill.name), Skill.state, func.count())
        .where(Skill.college_id == officer.college_id).group_by(func.lower(Skill.name), Skill.state)
    ):
        if state == "verified":
            verified[key] = n
        if state in ("verified", "evidence_linked"):
            linked[key] = linked.get(key, 0) + n

    rows = []
    for key, count in asked.items():
        jobs_pct = round(100 * count / len(jobs))
        v_pct = round(100 * verified.get(key, 0) / n_students) if n_students else 0
        l_pct = round(100 * linked.get(key, 0) / n_students) if n_students else 0
        rows.append({
            "skill": names[key], "jobs_pct": jobs_pct, "verified": verified.get(key, 0),
            "verified_pct": v_pct, "linked_pct": l_pct,
            "alert": jobs_pct >= ALERT_JOBS_PCT and v_pct < ALERT_COHORT_PCT,
        })
    rows.sort(key=lambda r: (not r["alert"], -(r["jobs_pct"] - r["verified_pct"])))
    return {"jobs": len(jobs), "students": n_students, "skills": rows}


# ---------- student ----------
@router.get("/my/jobs")
def my_jobs(user: User = Depends(student_only), db: Session = Depends(get_db)):
    skills = skill_states(db, user)
    jobs = db.scalars(select(JobProfile).where(
        JobProfile.college_id == user.college_id, JobProfile.status == "approved")).all()
    have_path = {p.job_id for p in db.scalars(select(LearningPath).where(LearningPath.user_id == user.id))}
    out = []
    for j in jobs:
        percent, rows = match_job(j.required_skills, skills)
        out.append({
            "id": j.id, "company_name": j.company_name, "role_title": j.role_title, "match": percent,
            "skills": rows, "gaps": sum(1 for r in rows if not r["closed"]), "has_path": j.id in have_path,
        })
    out.sort(key=lambda x: -x["match"])
    return out


@router.post("/my/jobs/{job_id}/path")
def make_path(job_id: int, user: User = Depends(student_only), db: Session = Depends(get_db)):
    job = get_job(db, job_id, user.college_id, approved_only=True)
    _, rows = match_job(job.required_skills, skill_states(db, user))
    gaps = sorted((r for r in rows if not r["closed"]), key=lambda r: 0 if r["importance"] == "must" else 1)
    if not gaps:
        raise HTTPException(400, "You already have verified proof for every skill this role needs.")
    items, source = build_path_items(job.role_title, job.company_name, gaps[:MAX_PATH_SKILLS])

    path = db.scalar(select(LearningPath).where(LearningPath.user_id == user.id, LearningPath.job_id == job.id))
    if not path:
        path = LearningPath(user_id=user.id, college_id=user.college_id, job_id=job.id)
        db.add(path)
    path.items, path.source, path.created_at = items, source, now()
    db.flush()
    log_event(db, college_id=user.college_id, action="path.generated",
              summary=f"Learning path built for {job.role_title} at {job.company_name} ({len(items)} skills)",
              actor=user, actor_type="agent", agent_name="Learning path agent", subject=user,
              entity_type="learning_path", entity_id=path.id,
              details={"job_id": job.id, "skills": [i["skill"] for i in items], "source": source})
    db.commit()
    return {"skills": len(items), "source": source}


@router.get("/my/paths")
def my_paths(user: User = Depends(student_only), db: Session = Depends(get_db)):
    skills = skill_states(db, user)
    rows = db.execute(
        select(LearningPath, JobProfile).join(JobProfile, JobProfile.id == LearningPath.job_id)
        .where(LearningPath.user_id == user.id).order_by(LearningPath.created_at.desc())
    ).all()
    out = []
    for path, job in rows:
        items, closed = [], 0
        for it in path.items:
            current = skills.get(it["skill"].lower())
            done = current == "verified"
            closed += int(done)
            items.append({**it, "current_state": current, "closed": done})
        out.append({
            "id": path.id, "company_name": job.company_name, "role_title": job.role_title,
            "source": path.source, "created_at": path.created_at, "closed": closed,
            "total": len(items), "items": items,
        })
    return out