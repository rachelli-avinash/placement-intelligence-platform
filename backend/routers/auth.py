from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session
from database import get_db
from models import User, College
from schemas import RegisterIn, LoginIn, TokenOut, UserOut, CollegeOut
from security import hash_password, verify_password, create_token
from deps import get_current_user
from auditlog import log_event

router = APIRouter(prefix="/api", tags=["auth"])


@router.get("/colleges", response_model=list[CollegeOut])
def list_colleges(db: Session = Depends(get_db)):
    return db.scalars(select(College).order_by(College.name)).all()


@router.post("/auth/register", response_model=UserOut, status_code=201)
def register(data: RegisterIn, db: Session = Depends(get_db)):
    if not db.get(College, data.college_id):
        raise HTTPException(400, "Unknown college")
    email = data.email.lower()
    if db.scalar(select(User).where(User.email == email)):
        raise HTTPException(400, "Email already registered")
    user = User(
        college_id=data.college_id,
        email=email,
        password_hash=hash_password(data.password),
        full_name=data.full_name,
        role="student",  # self-registration is always a student
    )
    db.add(user)
    db.flush()
    log_event(db, college_id=user.college_id, action="user.register",
              summary="Student account created", actor=user, subject=user,
              entity_type="user", entity_id=user.id)
    db.commit()
    db.refresh(user)
    return user


@router.post("/auth/login", response_model=TokenOut)
def login(data: LoginIn, db: Session = Depends(get_db)):
    user = db.scalar(select(User).where(User.email == data.email.lower()))
    if not user or not verify_password(data.password, user.password_hash):
        raise HTTPException(401, "Invalid email or password")
    log_event(db, college_id=user.college_id, action="auth.login",
              summary="Signed in", actor=user, subject=user, entity_type="user", entity_id=user.id)
    db.commit()
    token = create_token(user.id, user.role, user.college_id)
    return TokenOut(access_token=token, user=UserOut.model_validate(user))


@router.get("/auth/me", response_model=UserOut)
def me(user: User = Depends(get_current_user)):
    return user