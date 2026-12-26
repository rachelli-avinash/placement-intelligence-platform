from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select, func
from sqlalchemy.orm import Session
from auditlog import log_event

from database import get_db
from deps import require_role
from models import User, Skill, Evidence, SkillEvidence, SkillAttestation
from schemas import SkillDetail, SkillEvidenceOut, AttestIn, StudentSummary
from skills_engine import evaluate_user_skills, VALID_DAYS

router = APIRouter(prefix="/api/skills", tags=["skills"])
student_only = require_role("student")
officer_only = require_role("officer")

ORDER = {"verified": 0, "evidence_linked": 1, "observed": 2, "expired": 3, "claimed": 4}


def build_details(db: Session, skills: list[Skill]) -> list[SkillDetail]:
    ids = [s.id for s in skills]
    links, attested = {}, {}
    if ids:
        rows = db.execute(
            select(SkillEvidence, Evidence)
            .join(Evidence, Evidence.id == SkillEvidence.evidence_id)
            .where(SkillEvidence.skill_id.in_(ids))
        ).all()
        for link, ev in rows:
            links.setdefault(link.skill_id, []).append(SkillEvidenceOut(
                title=ev.title, url=ev.url,
                code_bytes=link.detail.get("bytes", 0), keyword_match=link.detail.get("keyword", False),
            ))
        att_rows = db.execute(
            select(SkillAttestation, User)
            .join(User, User.id == SkillAttestation.attested_by)
            .where(SkillAttestation.skill_id.in_(ids), SkillAttestation.revoked_at.is_(None))
            .order_by(SkillAttestation.attested_at)
        ).all()
        for att, officer in att_rows:
            attested[att.skill_id] = officer.full_name

    details = [
        SkillDetail(
            id=s.id, name=s.name, state=s.state, source=s.source, confidence=s.confidence,
            reason=s.reason, proof_date=s.proof_date, expires_at=s.expires_at,
            evidence=links.get(s.id, []), attested_by=attested.get(s.id),
        )
        for s in skills
    ]
    return sorted(details, key=lambda d: (ORDER.get(d.state, 9), d.name.lower()))


def skills_of(db: Session, user_id: int) -> list[Skill]:
    return db.scalars(select(Skill).where(Skill.user_id == user_id)).all()


@router.get("/me", response_model=list[SkillDetail])
def my_skills(user: User = Depends(student_only), db: Session = Depends(get_db)):
    return build_details(db, skills_of(db, user.id))


@router.post("/refresh", response_model=list[SkillDetail])
def refresh(user: User = Depends(student_only), db: Session = Depends(get_db)):
    evaluate_user_skills(db, user)
    db.commit()
    return build_details(db, skills_of(db, user.id))


@router.get("/officer/students", response_model=list[StudentSummary])
def officer_students(officer: User = Depends(officer_only), db: Session = Depends(get_db)):
    students = db.scalars(
        select(User).where(User.college_id == officer.college_id, User.role == "student").order_by(User.full_name)
    ).all()
    counts = db.execute(
        select(Skill.user_id, Skill.state, func.count())
        .where(Skill.college_id == officer.college_id)
        .group_by(Skill.user_id, Skill.state)
    ).all()
    table = {}
    for user_id, state, n in counts:
        table.setdefault(user_id, {})[state] = n
    return [
        StudentSummary(id=s.id, full_name=s.full_name, email=s.email, **table.get(s.id, {}))
        for s in students
    ]


@router.get("/officer/students/{user_id}", response_model=list[SkillDetail])
def officer_student_skills(user_id: int, officer: User = Depends(officer_only), db: Session = Depends(get_db)):
    student = db.scalar(select(User).where(
        User.id == user_id, User.college_id == officer.college_id, User.role == "student"))
    if not student:
        raise HTTPException(404, "Student not found")
    log_event(db, college_id=officer.college_id, action="data.view_student_skills",
              summary="Officer viewed a student's skill evidence", actor=officer, subject=student,
              entity_type="user", entity_id=student.id)
    db.commit()
    return build_details(db, skills_of(db, student.id))


def own_college_skill(db: Session, skill_id: int, officer: User) -> Skill:
    skill = db.scalar(select(Skill).where(Skill.id == skill_id, Skill.college_id == officer.college_id))
    if not skill:
        raise HTTPException(404, "Skill not found")
    return skill


@router.post("/{skill_id}/attest", response_model=SkillDetail)
def attest(skill_id: int, data: AttestIn, officer: User = Depends(officer_only), db: Session = Depends(get_db)):
    skill = own_college_skill(db, skill_id, officer)
    student = db.get(User, skill.user_id)
    now = datetime.now(timezone.utc)
    att = SkillAttestation(
        skill_id=skill.id, user_id=skill.user_id, college_id=skill.college_id, attested_by=officer.id,
        note=data.note.strip(), attested_at=now, expires_at=now + timedelta(days=VALID_DAYS),
    )
    db.add(att)
    db.flush()
    log_event(db, college_id=skill.college_id, action="skill.attested",
              summary=f"Mentor attestation for {skill.name}", actor=officer, subject=student,
              entity_type="skill", entity_id=skill.id,
              details={"note": att.note, "expires_at": att.expires_at.isoformat()})
    evaluate_user_skills(db, student)
    db.commit()
    db.refresh(skill)
    return build_details(db, [skill])[0]


@router.delete("/{skill_id}/attest", response_model=SkillDetail)
def revoke_attestation(skill_id: int, officer: User = Depends(officer_only), db: Session = Depends(get_db)):
    skill = own_college_skill(db, skill_id, officer)
    student = db.get(User, skill.user_id)
    now = datetime.now(timezone.utc)
    for att in db.scalars(select(SkillAttestation).where(
            SkillAttestation.skill_id == skill.id, SkillAttestation.revoked_at.is_(None))):
        att.revoked_at = now
    db.flush()
    log_event(db, college_id=skill.college_id, action="skill.attestation_revoked",
              summary=f"Mentor attestation revoked for {skill.name}", actor=officer, subject=student,
              entity_type="skill", entity_id=skill.id)
    evaluate_user_skills(db, student)
    db.commit()
    db.refresh(skill)
    return build_details(db, [skill])[0]