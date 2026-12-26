from datetime import datetime, timezone
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException
from pydantic import AwareDatetime, BaseModel, Field, model_validator
from sqlalchemy import select, func
from sqlalchemy.orm import Session
from auditlog import log_event

from database import get_db
from deps import require_role
from eligibility import evaluate
from models import User, StudentProfile, Skill, Drive, RuleVersion, EligibilityDecision, Appeal
from skills_engine import evaluate_user_skills
from taxonomy import canonical_name

router = APIRouter(prefix="/api", tags=["drives"])
officer_only = require_role("officer")
student_only = require_role("student")


# ---------- request shapes ----------
class DriveIn(BaseModel):
    company_name: str = Field(min_length=2, max_length=200)
    role_title: str = Field(min_length=2, max_length=200)
    description: str | None = Field(default=None, max_length=2000)
    venue: str | None = Field(default=None, max_length=200)
    starts_at: AwareDatetime
    ends_at: AwareDatetime

    @model_validator(mode="after")
    def check_times(self):
        if self.ends_at <= self.starts_at:
            raise ValueError("End time must be after the start time")
        return self


class StatusIn(BaseModel):
    status: Literal["draft", "open", "closed"]


class SkillRule(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    min_state: Literal["observed", "evidence_linked", "verified"] = "verified"


class RulesIn(BaseModel):
    min_cgpa: float | None = Field(default=None, ge=0, le=10)
    max_backlogs: int | None = Field(default=None, ge=0, le=50)
    batch_year: int | None = Field(default=None, ge=2000, le=2100)
    branches: list[str] = []
    required_skills: list[SkillRule] = []


class AppealIn(BaseModel):
    reason: str = Field(min_length=10, max_length=1000)


class ResolveIn(BaseModel):
    outcome: Literal["upheld", "overturned"]
    note: str = Field(min_length=3, max_length=500)


# ---------- helpers ----------
def now():
    return datetime.now(timezone.utc)


def latest_version(db: Session, drive_id: int):
    return db.scalar(select(func.max(RuleVersion.version)).where(RuleVersion.drive_id == drive_id))


def drive_dict(d: Drive, version=None):
    return {
        "id": d.id, "company_name": d.company_name, "role_title": d.role_title,
        "description": d.description, "venue": d.venue, "starts_at": d.starts_at,
        "ends_at": d.ends_at, "status": d.status, "rule_version": version,
    }


def get_drive(db: Session, drive_id: int, college_id: int) -> Drive:
    drive = db.scalar(select(Drive).where(Drive.id == drive_id, Drive.college_id == college_id))
    if not drive:
        raise HTTPException(404, "Drive not found")
    return drive


def check_clash(db: Session, college_id: int, start, end, exclude_id=None):
    query = select(Drive).where(
        Drive.college_id == college_id, Drive.status != "closed",
        Drive.starts_at < end, Drive.ends_at > start,
    )
    if exclude_id:
        query = query.where(Drive.id != exclude_id)
    other = db.scalar(query)
    if other:
        raise HTTPException(409, f"Clashes with the {other.company_name} drive scheduled at the same time")


# ---------- officer: drives ----------
@router.post("/drives", status_code=201)
def create_drive(data: DriveIn, officer: User = Depends(officer_only), db: Session = Depends(get_db)):
    check_clash(db, officer.college_id, data.starts_at, data.ends_at)
    drive = Drive(college_id=officer.college_id, created_by=officer.id, **data.model_dump())
    db.add(drive)
    db.flush()
    log_event(db, college_id=officer.college_id, action="drive.create",
              summary=f"Created drive: {drive.company_name} - {drive.role_title}",
              actor=officer, entity_type="drive", entity_id=drive.id)
    db.commit()
    db.refresh(drive)
    return drive_dict(drive)


@router.get("/drives")
def list_drives(officer: User = Depends(officer_only), db: Session = Depends(get_db)):
    versions = dict(db.execute(
        select(RuleVersion.drive_id, func.max(RuleVersion.version))
        .where(RuleVersion.college_id == officer.college_id).group_by(RuleVersion.drive_id)
    ).all())
    drives = db.scalars(select(Drive).where(Drive.college_id == officer.college_id).order_by(Drive.starts_at)).all()
    return [drive_dict(d, versions.get(d.id)) for d in drives]


@router.get("/drives/{drive_id}")
def one_drive(drive_id: int, officer: User = Depends(officer_only), db: Session = Depends(get_db)):
    drive = get_drive(db, drive_id, officer.college_id)
    return drive_dict(drive, latest_version(db, drive.id))


@router.put("/drives/{drive_id}/status")
def set_status(drive_id: int, data: StatusIn, officer: User = Depends(officer_only), db: Session = Depends(get_db)):
    drive = get_drive(db, drive_id, officer.college_id)
    version = latest_version(db, drive.id)
    if data.status == "open" and not version:
        raise HTTPException(400, "Set eligibility rules before opening the drive")
    if data.status != "closed":
        check_clash(db, officer.college_id, drive.starts_at, drive.ends_at, exclude_id=drive.id)
    old = drive.status
    drive.status = data.status
    log_event(db, college_id=drive.college_id, action="drive.status",
              summary=f"Drive {drive.id} status: {old} to {data.status}",
              actor=officer, entity_type="drive", entity_id=drive.id)
    db.commit()
    return drive_dict(drive, version)


# ---------- officer: rules ----------
@router.put("/drives/{drive_id}/rules")
def save_rules(drive_id: int, data: RulesIn, officer: User = Depends(officer_only), db: Session = Depends(get_db)):
    drive = get_drive(db, drive_id, officer.college_id)
    rules = {
        "min_cgpa": data.min_cgpa,
        "max_backlogs": data.max_backlogs,
        "batch_year": data.batch_year,
        "branches": [b.strip() for b in data.branches if b.strip()],
        "required_skills": [
            {"name": canonical_name(s.name), "min_state": s.min_state}
            for s in data.required_skills if s.name.strip()
        ],
    }
    last = db.scalar(select(RuleVersion).where(RuleVersion.drive_id == drive.id).order_by(RuleVersion.version.desc()))
    if last and last.rules == rules:
        return {"version": last.version, "created": False}
    version = (last.version if last else 0) + 1
    db.add(RuleVersion(
        drive_id=drive.id, college_id=drive.college_id, version=version,
        rules=rules, created_by=officer.id, created_at=now(),
    ))
    log_event(db, college_id=drive.college_id, action="rules.save",
              summary=f"Drive {drive.id}: eligibility rules saved as version {version}",
              actor=officer, entity_type="drive", entity_id=drive.id,
              details={"version": version, "rules": rules})
    db.commit()
    return {"version": version, "created": True}


@router.get("/drives/{drive_id}/rules")
def rule_history(drive_id: int, officer: User = Depends(officer_only), db: Session = Depends(get_db)):
    drive = get_drive(db, drive_id, officer.college_id)
    rows = db.scalars(select(RuleVersion).where(RuleVersion.drive_id == drive.id).order_by(RuleVersion.version.desc())).all()
    return [{"version": r.version, "rules": r.rules, "created_at": r.created_at} for r in rows]


# ---------- officer: decisions ----------
@router.post("/drives/{drive_id}/evaluate")
def evaluate_drive(drive_id: int, officer: User = Depends(officer_only), db: Session = Depends(get_db)):
    drive = get_drive(db, drive_id, officer.college_id)
    rv = db.scalar(select(RuleVersion).where(RuleVersion.drive_id == drive.id).order_by(RuleVersion.version.desc()))
    if not rv:
        raise HTTPException(400, "Set eligibility rules first")

    students = db.scalars(select(User).where(User.college_id == officer.college_id, User.role == "student")).all()
    for s in students:
        evaluate_user_skills(db, s)  # makes sure expired proofs are marked before we decide
    db.flush()

    profiles = {p.user_id: p for p in db.scalars(select(StudentProfile).where(StudentProfile.college_id == officer.college_id))}
    by_user = {}
    for uid, name, state in db.execute(
        select(Skill.user_id, Skill.name, Skill.state).where(Skill.college_id == officer.college_id)
    ):
        by_user.setdefault(uid, {})[name] = state
    existing = {d.user_id: d for d in db.scalars(select(EligibilityDecision).where(EligibilityDecision.drive_id == drive.id))}

    eligible_count = checked = skipped = 0
    for s in students:
        old = existing.get(s.id)
        if old and old.overridden:
            skipped += 1
            continue  # an officer's override is never silently replaced
        eligible, checks, inputs = evaluate(rv.rules, profiles.get(s.id), by_user.get(s.id, {}))
        dec = old or EligibilityDecision(drive_id=drive.id, college_id=drive.college_id, user_id=s.id)
        dec.rule_version, dec.eligible, dec.checks, dec.inputs = rv.version, eligible, checks, inputs
        dec.status, dec.decided_at = "draft", now()
        db.add(dec)
        db.flush()
        log_event(db, college_id=drive.college_id, action="eligibility.decision",
                  summary=f"Drive {drive.id}: {'eligible' if eligible else 'not eligible'} under rules v{rv.version} (draft)",
                  actor=officer, actor_type="agent", agent_name="Eligibility agent", subject=s,
                  entity_type="eligibility_decision", entity_id=dec.id,
                  details={"drive_id": drive.id, "rule_version": rv.version, "eligible": eligible,
                           "failed_rules": [c["rule"] for c in checks if not c["passed"]]})
        checked += 1
        eligible_count += int(eligible)

    log_event(db, college_id=drive.college_id, action="eligibility.evaluated",
              summary=f"Evaluated drive {drive.id}: {checked} students, {eligible_count} eligible, rules v{rv.version}",
              actor=officer, entity_type="drive", entity_id=drive.id,
              details={"evaluated": checked, "eligible": eligible_count,
                       "rule_version": rv.version, "skipped_overridden": skipped})
    db.commit()
    return {"evaluated": checked, "eligible": eligible_count, "rule_version": rv.version}


@router.get("/drives/{drive_id}/decisions")
def list_decisions(drive_id: int, officer: User = Depends(officer_only), db: Session = Depends(get_db)):
    drive = get_drive(db, drive_id, officer.college_id)
    rows = db.execute(
        select(EligibilityDecision, User).join(User, User.id == EligibilityDecision.user_id)
        .where(EligibilityDecision.drive_id == drive.id).order_by(User.full_name)
    ).all()
    appeals = {a.decision_id: a for a in db.scalars(select(Appeal).where(Appeal.drive_id == drive.id))}
    out = []
    for dec, student in rows:
        a = appeals.get(dec.id)
        out.append({
            "decision_id": dec.id, "user_id": student.id, "full_name": student.full_name,
            "email": student.email, "eligible": dec.eligible, "status": dec.status,
            "overridden": dec.overridden, "override_note": dec.override_note,
            "rule_version": dec.rule_version, "checks": dec.checks,
            "appeal": {"id": a.id, "status": a.status, "reason": a.reason, "officer_note": a.officer_note} if a else None,
        })
    return out


@router.post("/drives/{drive_id}/publish")
def publish(drive_id: int, officer: User = Depends(officer_only), db: Session = Depends(get_db)):
    drive = get_drive(db, drive_id, officer.college_id)
    drafts = db.scalars(select(EligibilityDecision).where(
        EligibilityDecision.drive_id == drive.id, EligibilityDecision.status == "draft")).all()
    if not drafts:
        raise HTTPException(400, "Nothing to publish. Run Evaluate first.")
    for d in drafts:
        d.status = "published"
    log_event(db, college_id=drive.college_id, action="decisions.published",
              summary=f"Drive {drive.id}: {len(drafts)} eligibility decisions approved and published",
              actor=officer, entity_type="drive", entity_id=drive.id, details={"count": len(drafts)})
    db.commit()
    return {"published": len(drafts)}

@router.post("/appeals/{appeal_id}/resolve")
def resolve_appeal(appeal_id: int, data: ResolveIn, officer: User = Depends(officer_only), db: Session = Depends(get_db)):
    appeal = db.scalar(select(Appeal).where(
        Appeal.id == appeal_id, Appeal.college_id == officer.college_id, Appeal.status == "pending"))
    if not appeal:
        raise HTTPException(404, "Pending appeal not found")
    dec = db.get(EligibilityDecision, appeal.decision_id)
    if data.outcome == "overturned":
        dec.eligible, dec.overridden, dec.override_note, dec.status = True, True, data.note.strip(), "published"
    appeal.status, appeal.officer_note = data.outcome, data.note.strip()
    appeal.resolved_by, appeal.resolved_at = officer.id, now()
    log_event(db, college_id=appeal.college_id, action="appeal.resolved",
              summary=f"Appeal {data.outcome} for drive {appeal.drive_id}",
              actor=officer, subject=db.get(User, appeal.user_id),
              entity_type="appeal", entity_id=appeal.id,
              details={"outcome": data.outcome, "note": data.note.strip(), "decision_id": dec.id})
    db.commit()
    return {"status": appeal.status}


# ---------- student ----------
@router.get("/my/drives")
def my_drives(user: User = Depends(student_only), db: Session = Depends(get_db)):
    drives = db.scalars(select(Drive).where(
        Drive.college_id == user.college_id, Drive.status == "open").order_by(Drive.starts_at)).all()
    decisions = {d.drive_id: d for d in db.scalars(select(EligibilityDecision).where(EligibilityDecision.user_id == user.id))}
    appeals = {a.decision_id: a for a in db.scalars(select(Appeal).where(Appeal.user_id == user.id))}
    out = []
    for d in drives:
        dec = decisions.get(d.id)
        if dec and dec.status != "published":
            dec = None  # students only see decisions an officer has published
        a = appeals.get(dec.id) if dec else None
        out.append({
            **drive_dict(d),
            "decision": {
                "eligible": dec.eligible, "rule_version": dec.rule_version, "checks": dec.checks,
                "overridden": dec.overridden, "override_note": dec.override_note,
            } if dec else None,
            "appeal": {"status": a.status, "reason": a.reason, "officer_note": a.officer_note} if a else None,
        })
    return out


@router.post("/drives/{drive_id}/appeal", status_code=201)
def appeal(drive_id: int, data: AppealIn, user: User = Depends(student_only), db: Session = Depends(get_db)):
    drive = get_drive(db, drive_id, user.college_id)
    dec = db.scalar(select(EligibilityDecision).where(
        EligibilityDecision.drive_id == drive.id, EligibilityDecision.user_id == user.id,
        EligibilityDecision.status == "published"))
    if not dec:
        raise HTTPException(404, "No published decision for this drive")
    if dec.eligible:
        raise HTTPException(400, "You are already eligible for this drive")
    if db.scalar(select(Appeal).where(Appeal.decision_id == dec.id)):
        raise HTTPException(400, "You have already appealed this decision")
    item = Appeal(
        decision_id=dec.id, drive_id=drive.id, user_id=user.id, college_id=user.college_id,
        reason=data.reason.strip(), created_at=now(),
    )
    db.add(item)
    db.flush()
    log_event(db, college_id=user.college_id, action="appeal.created",
              summary=f"Student appealed the decision for drive {drive.id}",
              actor=user, subject=user, entity_type="appeal", entity_id=item.id,
              details={"reason": item.reason, "decision_id": dec.id})
    db.commit()
    return {"status": "pending"}