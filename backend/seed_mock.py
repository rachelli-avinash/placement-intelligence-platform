from sqlalchemy import select

from database import SessionLocal, Base, engine
from mock_data import CODING, INTERVIEW
from models import College, MockQuestion

Base.metadata.create_all(bind=engine)
db = SessionLocal()
added = 0

for college in db.scalars(select(College)):
    have = {(q.kind, q.text) for q in db.scalars(select(MockQuestion).where(MockQuestion.college_id == college.id))}

    for c in CODING:
        if ("coding", c["text"]) in have:
            continue
        db.add(MockQuestion(
            college_id=college.id, kind="coding", topic=c["topic"], text=c["text"], fn_name=c["fn_name"],
            starter=f"{c['sig']}\n    # write your code here\n    pass\n", tests=c["tests"],
        ))
        added += 1

    for role, items in INTERVIEW.items():
        for topic, text, keywords in items:
            if ("interview", text) in have:
                continue
            db.add(MockQuestion(college_id=college.id, kind="interview", topic=topic, role=role,
                                text=text, keywords=keywords))
            added += 1

db.commit()
print(f"Added {added} questions")