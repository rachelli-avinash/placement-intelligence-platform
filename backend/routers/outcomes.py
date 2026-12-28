from datetime import datetime, timezone
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select, and_
from sqlalchemy.orm import Session

from auditlog import log_event
from database import get_db
from deps import require_role
from models import User, Drive, EligibilityDecision, DriveCandidate, HigherStudy

router = APIRouter(prefix="/api", tags=["outcomes"])
officer_only = require_role("officer")


class StageIn(BaseModel):
    stage: Literal["none", "shortlisted", "offered", "rejected"]
    ctc_lpa: float | None = Field(default=None, gt=0, le=200)


class StudyIn(BaseModel):
    institution: str = Field(min_length=2, max_length=200)
    program: str | None = Field(default=None, max_length=120)


def now():
    return datetime.now(timezone.utc)


def get_drive(db: Session, drive_id: int, college_id: int) -> Drive:
    drive = db.scalar(select(Drive).where(Drive.id == drive_id, Drive.college_id == college_id))
    if not drive:
        raise HTTPException(404, "Drive not found")
    return drive


def get_student(db: Session, user_id: int, college_id: int) -> User:
    student = db.scalar(select(User).where(User.id == user_id, User.college_id == college_id, User.role == "student"))
    if not student:
        raise HTTPException(404, "Student not found")
    return student


@router.get("/drives/{drive_id}/candidates")
def candidates(drive_id: int, officer: User = Depends(officer_only), db: Session = Depends(get_db)):
    drive = get_drive(db, drive_id, officer.college_id)
    rows = db.execute(
        select(User, DriveCandidate)
        .join(EligibilityDecision, EligibilityDecision.user_id == User.id)
        .outerjoin(DriveCandidate, and_(DriveCandidate.drive_id == drive.id, DriveCandidate.user_id == User.id))
        .where(EligibilityDecision.drive_id == drive.id, EligibilityDecision.status == "published",
               EligibilityDecision.eligible.is_(True))
        .order_by(User.full_name)
    ).all()
    return [{"user_id": u.id, "full_name": u.full_name, "email": u.email,
             "stage": c.stage if c else "none", "ctc_lpa": c.ctc_lpa if c else None} for u, c in rows]


@router.put("/drives/{drive_id}/candidates/{user_id}")
def set_stage(drive_id: int, user_id: int, data: StageIn,
              officer: User = Depends(officer_only), db: Session = Depends(get_db)):
    drive = get_drive(db, drive_id, officer.college_id)
    student = get_student(db, user_id, officer.college_id)
    eligible = db.scalar(select(EligibilityDecision.id).where(
        EligibilityDecision.drive_id == drive.id, EligibilityDecision.user_id == student.id,
        EligibilityDecision.status == "published", EligibilityDecision.eligible.is_(True)))
    if not eligible:
        raise HTTPException(400, "Only students with a published, eligible decision can be shortlisted")
    row = db.scalar(select(DriveCandidate).where(
        DriveCandidate.drive_id == drive.id, DriveCandidate.user_id == student.id))

    if data.stage == "none":
        if row:
            db.delete(row)
            log_event(db, college_id=drive.college_id, action="candidate.cleared",
                      summary=f"Drive {drive.id}: selection record removed", actor=officer, subject=student,
                      entity_type="drive", entity_id=drive.id)
            db.commit()
        return {"stage": "none"}

    if data.stage == "offered" and data.ctc_lpa is None:
        raise HTTPException(400, "Enter the package (LPA) for an offer")
    if not row:
        row = DriveCandidate(drive_id=drive.id, user_id=student.id, college_id=drive.college_id,
                             stage=data.stage, updated_at=now(), updated_by=officer.id)
        db.add(row)
    row.stage = data.stage
    row.ctc_lpa = data.ctc_lpa if data.stage == "offered" else None
    if data.stage in ("shortlisted", "offered") and not row.shortlisted_at:
        row.shortlisted_at = now()
    row.updated_at, row.updated_by = now(), officer.id
    db.flush()
    log_event(db, college_id=drive.college_id, action="candidate.stage",
              summary=f"Drive {drive.id}: candidate marked {data.stage}", actor=officer, subject=student,
              entity_type="drive", entity_id=drive.id, details={"stage": data.stage, "ctc_lpa": row.ctc_lpa})
    db.commit()
    return {"stage": row.stage}


@router.get("/outcomes/students")
def outcome_students(officer: User = Depends(officer_only), db: Session = Depends(get_db)):
    rows = db.execute(
        select(User, HigherStudy).outerjoin(HigherStudy, HigherStudy.user_id == User.id)
        .where(User.college_id == officer.college_id, User.role == "student").order_by(User.full_name)
    ).all()
    return [{"user_id": u.id, "full_name": u.full_name, "email": u.email,
             "institution": h.institution if h else None, "program": h.program if h else None} for u, h in rows]


@router.put("/outcomes/higher-studies/{user_id}")
def set_higher_studies(user_id: int, data: StudyIn, officer: User = Depends(officer_only),
                       db: Session = Depends(get_db)):
    student = get_student(db, user_id, officer.college_id)
    row = db.scalar(select(HigherStudy).where(HigherStudy.user_id == student.id))
    if not row:
        row = HigherStudy(user_id=student.id, college_id=student.college_id, recorded_by=officer.id, recorded_at=now())
        db.add(row)
    row.institution, row.program = data.institution.strip(), (data.program or "").strip() or None
    row.recorded_by, row.recorded_at = officer.id, now()
    db.flush()
    log_event(db, college_id=student.college_id, action="outcome.higher_studies",
              summary="Higher studies outcome recorded", actor=officer, subject=student,
              entity_type="user", entity_id=student.id)
    db.commit()
    return {"ok": True}


@router.delete("/outcomes/higher-studies/{user_id}", status_code=204)
def clear_higher_studies(user_id: int, officer: User = Depends(officer_only), db: Session = Depends(get_db)):
    student = get_student(db, user_id, officer.college_id)
    row = db.scalar(select(HigherStudy).where(HigherStudy.user_id == student.id))
    if row:
        db.delete(row)
        log_event(db, college_id=student.college_id, action="outcome.higher_studies_cleared",
                  summary="Higher studies outcome removed", actor=officer, subject=student,
                  entity_type="user", entity_id=student.id)
        db.commit()