from sqlalchemy import select
from database import SessionLocal, Base, engine
from models import College, User
from security import hash_password

Base.metadata.create_all(bind=engine)
db = SessionLocal()

college = db.scalar(select(College).where(College.code == "BVRIT"))
if not college:
    college = College(name="B V Raju Institute of Technology", code="BVRIT")
    db.add(college)
    db.flush()

if not db.scalar(select(User).where(User.email == "officer@bvrit-demo.com")):
    db.add(User(
        college_id=college.id,
        email="officer@bvrit-demo.com",
        password_hash=hash_password("Officer@123"),
        full_name="T&P Officer",
        role="officer",
    ))

db.commit()
print("Seed done")