from datetime import datetime, timedelta, timezone

from sqlalchemy import select

from database import SessionLocal, Base, engine
from models import (College, User, StudentProfile, StudentDemographics, Skill, SkillAttestation, Drive,
                    EligibilityDecision, DriveCandidate, HigherStudy)
from security import hash_password

Base.metadata.create_all(bind=engine)
db = SessionLocal()
now = datetime.now(timezone.utc)

college = db.scalar(select(College).where(College.code == "BVRIT"))
officer = db.scalar(select(User).where(User.email == "officer@bvrit-demo.com"))
if db.scalar(select(User).where(User.email == "demo01@bvrit-demo.com")):
    print("Demo data already exists")
    raise SystemExit

pw = hash_password("Demo@12345")
BRANCHES = ["CSE", "CSE", "CSE", "IT", "IT", "ECE", "ECE", "EEE"]
SKILLS = ["Python", "SQL", "Java", "JavaScript", "React", "Docker"]
CATEGORIES = ["general", "obc", "sc", "st", "ews", "general"]

drive = Drive(college_id=college.id, company_name="Demo Campus Drive", role_title="Software Engineer",
              description="Synthetic demo data", venue="Seminar Hall", starts_at=now - timedelta(days=30),
              ends_at=now - timedelta(days=30) + timedelta(hours=6), status="closed", created_by=officer.id)
db.add(drive)
db.flush()

for i in range(1, 31):
    female = i % 3 == 0
    user = User(college_id=college.id, email=f"demo{i:02d}@bvrit-demo.com", password_hash=pw,
                full_name=f"Demo Student {i:02d}", role="student")
    db.add(user)
    db.flush()
    db.add(StudentProfile(user_id=user.id, college_id=college.id, roll_no=f"DEMO{i:02d}", branch=BRANCHES[i % 8],
                          batch_year=2027, cgpa=round(6.0 + (i % 5) * 0.7, 1), backlogs=i % 2))
    db.add(StudentDemographics(user_id=user.id, college_id=college.id, gender="female" if female else "male",
                               category=CATEGORIES[i % 6], updated_at=now))
    for j in range(2 + i % 2):
        name = SKILLS[(i + j) % 6]
        is_verified = (i + j) % 2 == 0
        skill = Skill(user_id=user.id, college_id=college.id, name=name, source="student",
                      state="verified" if is_verified else "claimed", confidence=0.9 if is_verified else 0.0,
                      reason="Demo data", evaluated_at=now,
                      proof_date=now if is_verified else None,
                      expires_at=now + timedelta(days=365) if is_verified else None)
        db.add(skill)
        db.flush()
        if is_verified:
            db.add(SkillAttestation(skill_id=skill.id, user_id=user.id, college_id=college.id,
                                    attested_by=officer.id, note="Demo data", attested_at=now,
                                    expires_at=now + timedelta(days=365)))
    db.add(EligibilityDecision(drive_id=drive.id, college_id=college.id, user_id=user.id, rule_version=1,
                               eligible=True, checks=[], inputs={}, status="published", decided_at=now))

    shortlisted = (i % 6 == 0) if female else (i % 7 != 0)
    offered = shortlisted and i % 2 == 0 and i < 29
    if shortlisted:
        db.add(DriveCandidate(drive_id=drive.id, user_id=user.id, college_id=college.id,
                              stage="offered" if offered else "rejected", ctc_lpa=3.5 + (i % 8) if offered else None,
                              shortlisted_at=now - timedelta(days=30 - (i % 5)), updated_at=now,
                              updated_by=officer.id))
    if i >= 29:
        db.add(HigherStudy(user_id=user.id, college_id=college.id, institution="Demo University",
                           program="M.Tech", recorded_by=officer.id, recorded_at=now))

db.commit()
print("Created 30 demo students")