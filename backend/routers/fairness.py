from datetime import datetime, timezone
from typing import Literal

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from auditlog import log_event
from database import get_db
from deps import require_role
from models import User, StudentProfile, StudentDemographics, EligibilityDecision, DriveCandidate

router = APIRouter(prefix="/api", tags=["fairness"])
student_only = require_role("student")
officer_only = require_role("officer")

MIN_GROUP = 5
FOUR_FIFTHS = 0.8
Gender = Literal["female", "male", "other", "prefer_not_to_say"]
Category = Literal["general", "ews", "obc", "sc", "st", "other", "prefer_not_to_say"]


class DemographicsIn(BaseModel):
    gender: Gender | None = None
    category: Category | None = None


class ReviewIn(BaseModel):
    dimension: Literal["branch", "gender", "category"]
    stage: Literal["shortlisted", "offered"]
    group: str = Field(min_length=1, max_length=60)
    note: str = Field(min_length=10, max_length=500)


@router.get("/profile/demographics")
def get_demographics(user: User = Depends(student_only), db: Session = Depends(get_db)):
    d = db.scalar(select(StudentDemographics).where(StudentDemographics.user_id == user.id))
    return {"gender": d.gender if d else None, "category": d.category if d else None}


@router.put("/profile/demographics")
def save_demographics(data: DemographicsIn, user: User = Depends(student_only), db: Session = Depends(get_db)):
    d = db.scalar(select(StudentDemographics).where(StudentDemographics.user_id == user.id))
    if not d:
        d = StudentDemographics(user_id=user.id, college_id=user.college_id)
        db.add(d)
    d.gender, d.category, d.updated_at = data.gender, data.category, datetime.now(timezone.utc)
    db.flush()
    log_event(db, college_id=user.college_id, action="demographics.update",
              summary="Optional diversity information updated (used only for aggregate fairness monitoring)",
              actor=user, subject=user, entity_type="user", entity_id=user.id)
    db.commit()
    return {"ok": True}


@router.get("/fairness")
def fairness(dimension: Literal["branch", "gender", "category"] = "gender",
             stage: Literal["shortlisted", "offered"] = "shortlisted",
             batch_year: int | None = None,
             officer: User = Depends(officer_only), db: Session = Depends(get_db)):
    cid = officer.college_id
    students = db.scalars(select(User).where(User.college_id == cid, User.role == "student")).all()
    profiles = {p.user_id: p for p in db.scalars(select(StudentProfile).where(StudentProfile.college_id == cid))}
    demo = {d.user_id: d for d in db.scalars(select(StudentDemographics).where(StudentDemographics.college_id == cid))}
    eligible_ids = set(db.scalars(select(EligibilityDecision.user_id).where(
        EligibilityDecision.college_id == cid, EligibilityDecision.status == "published",
        EligibilityDecision.eligible.is_(True))))

    reached = set()
    for c in db.scalars(select(DriveCandidate).where(DriveCandidate.college_id == cid)):
        if (stage == "offered" and c.stage == "offered") or (stage == "shortlisted" and c.shortlisted_at):
            reached.add(c.user_id)

    groups = {}
    for s in students:
        if s.id not in eligible_ids:
            continue
        p = profiles.get(s.id)
        if batch_year and (not p or p.batch_year != batch_year):
            continue
        if dimension == "branch":
            label = (p.branch or "").strip().upper() if p else ""
        else:
            d = demo.get(s.id)
            label = getattr(d, dimension) if d else None
        if not label or label == "prefer_not_to_say":
            label = "Not stated"
        g = groups.setdefault(label, [0, 0])
        g[0] += 1
        g[1] += int(s.id in reached)

    assessable = {k: v for k, v in groups.items() if k != "Not stated" and v[0] >= MIN_GROUP}
    top = max((v[1] / v[0] for v in assessable.values()), default=0)

    rows = []
    for name, (n, selected) in sorted(groups.items()):
        if name == "Not stated" or n < MIN_GROUP:
            rows.append({"group": name, "assessable": False, "n": n if n >= MIN_GROUP else None,
                         "selected": None, "rate": None, "ratio": None, "flag": False,
                         "reason": "Not stated by the student" if name == "Not stated" else f"Fewer than {MIN_GROUP} students"})
            continue
        rate = selected / n
        ratio = round(rate / top, 2) if top > 0 else None
        rows.append({"group": name, "assessable": True, "n": n, "selected": selected,
                     "rate": round(100 * rate, 1), "ratio": ratio,
                     "flag": ratio is not None and ratio < FOUR_FIFTHS, "reason": None})

    enough = len(assessable) >= 2
    return {"dimension": dimension, "stage": stage, "enough_data": enough, "groups": rows,
            "flagged": sum(1 for r in rows if r["flag"]) if enough else 0}


@router.post("/fairness/review")
def record_review(data: ReviewIn, officer: User = Depends(officer_only), db: Session = Depends(get_db)):
    log_event(db, college_id=officer.college_id, action="fairness.reviewed",
              summary=f"Fairness review recorded: {data.dimension} / {data.group} ({data.stage})",
              actor=officer, entity_type="fairness", details=data.model_dump())
    db.commit()
    return {"ok": True}