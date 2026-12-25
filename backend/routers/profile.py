from fastapi import APIRouter, Depends, HTTPException, Response
from sqlalchemy import select
from sqlalchemy.orm import Session
from database import get_db
from models import User, StudentProfile, Project, Certificate, Skill
from schemas import (ProfileIn, ProfileFull, ProfileOut, ProjectIn, ProjectOut,
                     CertificateIn, CertificateOut, SkillIn, SkillOut)
from deps import require_role
from resume import build_resume
from taxonomy import canonical_name
from skills_engine import evaluate_user_skills

router = APIRouter(prefix="/api/profile", tags=["profile"])
student_only = require_role("student")


def get_or_create_profile(db: Session, user: User) -> StudentProfile:
    profile = db.scalar(select(StudentProfile).where(StudentProfile.user_id == user.id))
    if not profile:
        profile = StudentProfile(user_id=user.id, college_id=user.college_id)
        db.add(profile)
        db.commit()
        db.refresh(profile)
    return profile


def own_items(db: Session, model, user: User):
    return db.scalars(select(model).where(model.user_id == user.id).order_by(model.id)).all()


def delete_own(db: Session, model, item_id: int, user: User):
    item = db.scalar(select(model).where(model.id == item_id, model.user_id == user.id))
    if not item:
        raise HTTPException(404, "Not found")
    db.delete(item)
    db.commit()


@router.get("/me", response_model=ProfileFull)
def get_profile(user: User = Depends(student_only), db: Session = Depends(get_db)):
    profile = get_or_create_profile(db, user)
    return ProfileFull(
        **ProfileOut.model_validate(profile).model_dump(),
        projects=[ProjectOut.model_validate(x) for x in own_items(db, Project, user)],
        certificates=[CertificateOut.model_validate(x) for x in own_items(db, Certificate, user)],
        skills=[SkillOut.model_validate(x) for x in own_items(db, Skill, user)],
    )


@router.put("/me", response_model=ProfileOut)
def update_profile(data: ProfileIn, user: User = Depends(student_only), db: Session = Depends(get_db)):
    profile = get_or_create_profile(db, user)
    for key, value in data.model_dump().items():
        setattr(profile, key, value)
    db.commit()
    db.refresh(profile)
    return profile


@router.post("/projects", response_model=ProjectOut, status_code=201)
def add_project(data: ProjectIn, user: User = Depends(student_only), db: Session = Depends(get_db)):
    item = Project(user_id=user.id, college_id=user.college_id, **data.model_dump())
    db.add(item)
    db.commit()
    db.refresh(item)
    return item


@router.delete("/projects/{item_id}", status_code=204)
def delete_project(item_id: int, user: User = Depends(student_only), db: Session = Depends(get_db)):
    delete_own(db, Project, item_id, user)


@router.post("/certificates", response_model=CertificateOut, status_code=201)
def add_certificate(data: CertificateIn, user: User = Depends(student_only), db: Session = Depends(get_db)):
    item = Certificate(user_id=user.id, college_id=user.college_id, **data.model_dump())
    db.add(item)
    db.commit()
    db.refresh(item)
    return item


@router.delete("/certificates/{item_id}", status_code=204)
def delete_certificate(item_id: int, user: User = Depends(student_only), db: Session = Depends(get_db)):
    delete_own(db, Certificate, item_id, user)


@router.post("/skills", response_model=SkillOut, status_code=201)
def add_skill(data: SkillIn, user: User = Depends(student_only), db: Session = Depends(get_db)):
    name = canonical_name(data.name)
    exists = db.scalar(select(Skill).where(Skill.user_id == user.id, Skill.name.ilike(name)))
    if exists:
        raise HTTPException(400, "Skill already added")
    item = Skill(user_id=user.id, college_id=user.college_id, name=name, state="claimed", source="student")
    db.add(item)
    db.flush()
    evaluate_user_skills(db, user)  # may immediately find evidence for it
    db.commit()
    db.refresh(item)
    return item


@router.delete("/skills/{item_id}", status_code=204)
def delete_skill(item_id: int, user: User = Depends(student_only), db: Session = Depends(get_db)):
    delete_own(db, Skill, item_id, user)


@router.get("/resume")
def download_resume(user: User = Depends(student_only), db: Session = Depends(get_db)):
    profile = get_or_create_profile(db, user)
    pdf = build_resume(
        user, profile,
        own_items(db, Project, user),
        own_items(db, Certificate, user),
        own_items(db, Skill, user),
    )
    return Response(
        content=pdf,
        media_type="application/pdf",
        headers={"Content-Disposition": 'attachment; filename="resume.pdf"'},
    )