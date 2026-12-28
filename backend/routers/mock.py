import random
import re
from datetime import datetime, timezone
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field, model_validator
from sqlalchemy import select
from sqlalchemy.orm import Session

from aptitude_gen import generate
from auditlog import log_event
from database import get_db
from deps import require_role
from models import User, MockQuestion, MockAttempt

student_router = APIRouter(prefix="/api/mock", tags=["mock"])
admin_router = APIRouter(prefix="/api/mock-admin", tags=["mock-admin"])
student_only = require_role("student")
officer_only = require_role("officer")

APT_COUNT, CODING_COUNT, CODING_MARKS = 30, 2, 10
INTERVIEW_COUNT, INTERVIEW_MARKS = 5, 4
ORDER = ["aptitude", "coding", "interview"]

TOPIC_SKILL = {
    "SQL": "SQL", "Databases": "SQL", "APIs": "REST API", "Python": "Python", "JavaScript": "JavaScript",
    "React": "React", "CSS": "CSS", "HTML": "HTML", "Strings": "Data Structures",
    "Arrays": "Data Structures", "Problem solving": "Algorithms",
}


def now():
    return datetime.now(timezone.utc)


# ---------- helpers ----------
def active_questions(db: Session, college_id: int, kind: str, role: str | None = None):
    rows = db.scalars(select(MockQuestion).where(
        MockQuestion.college_id == college_id, MockQuestion.kind == kind, MockQuestion.active.is_(True))).all()
    if kind == "interview":
        rows = [r for r in rows if r.role is None or r.role == role]
    return rows


def role_list(db: Session, college_id: int):
    return sorted(db.scalars(select(MockQuestion.role).where(
        MockQuestion.college_id == college_id, MockQuestion.kind == "interview",
        MockQuestion.active.is_(True), MockQuestion.role.is_not(None)).distinct()).all())


def build_paper(db: Session, user: User, role: str) -> dict:
    bank = active_questions(db, user.college_id, "aptitude")
    picked = random.sample(bank, min(APT_COUNT, len(bank)))
    aptitude = [{"topic": q.topic, "text": q.text, "options": q.options, "correct": q.correct_index} for q in picked]
    aptitude += generate(APT_COUNT - len(aptitude))
    random.shuffle(aptitude)

    coding = active_questions(db, user.college_id, "coding")
    interview = active_questions(db, user.college_id, "interview", role)
    if len(coding) < CODING_COUNT or len(interview) < INTERVIEW_COUNT:
        raise HTTPException(400, "The question bank is not ready for this role. Ask your officer to add questions.")

    return {
        "aptitude": aptitude,
        "coding": [{"topic": q.topic, "text": q.text, "fn_name": q.fn_name, "starter": q.starter,
                    "tests": q.tests, "marks": CODING_MARKS} for q in random.sample(coding, CODING_COUNT)],
        "interview": [{"topic": q.topic, "text": q.text, "keywords": q.keywords, "marks": INTERVIEW_MARKS}
                      for q in random.sample(interview, INTERVIEW_COUNT)],
    }


def public_questions(paper: dict, rnd: str):
    if rnd == "aptitude":
        return [{"text": q["text"], "options": q["options"]} for q in paper["aptitude"]]
    if rnd == "coding":
        return [{"text": q["text"], "fn_name": q["fn_name"], "starter": q["starter"], "tests": q["tests"]}
                for q in paper["coding"]]
    return [{"text": q["text"]} for q in paper["interview"]]


def next_round(attempt: MockAttempt):
    return next((r for r in ORDER if r not in attempt.answers), None)


def own_attempt(db: Session, attempt_id: int, user: User) -> MockAttempt:
    attempt = db.scalar(select(MockAttempt).where(MockAttempt.id == attempt_id, MockAttempt.user_id == user.id))
    if not attempt:
        raise HTTPException(404, "Mock drive not found")
    return attempt


def check_turn(attempt: MockAttempt, rnd: str):
    if attempt.status != "in_progress":
        raise HTTPException(409, "This mock drive is already finished")
    if next_round(attempt) != rnd:
        raise HTTPException(409, "This round is not open right now")


def score_keywords(text: str, keywords: list, marks: float):
    hits, missed = 0, []
    for kw in keywords:
        options = [a.strip() for a in kw.split("|") if a.strip()]
        if any(re.search(r"\b" + re.escape(a), text, re.IGNORECASE) for a in options):
            hits += 1
        else:
            missed.append(options[0])
    return round(marks * hits / len(keywords), 1), missed


def build_report(attempt: MockAttempt) -> dict:
    ans = attempt.answers
    rounds, topics = {}, {}
    for key, name in (("aptitude", "aptitude"), ("coding", "machine"), ("interview", "interview")):
        items = ans[key]
        rounds[name] = {"score": round(sum(i["marks"] for i in items), 1), "total": round(sum(i["max"] for i in items), 1)}
        for i in items:
            t = topics.setdefault(i["topic"], [0.0, 0.0])
            t[0] += i["marks"]
            t[1] += i["max"]

    table = sorted(
        ({"topic": k, "earned": round(v[0], 1), "max": round(v[1], 1), "pct": round(100 * v[0] / v[1])}
         for k, v in topics.items() if v[1] > 0),
        key=lambda x: x["pct"],
    )
    weak = [t["topic"] for t in table if t["pct"] < 50]
    lost = sorted(({"topic": t["topic"], "lost": round(t["max"] - t["earned"], 1)} for t in table if t["max"] > t["earned"]),
                  key=lambda x: -x["lost"])
    suggested = list(dict.fromkeys(TOPIC_SKILL[t] for t in weak if t in TOPIC_SKILL))
    return {
        "id": attempt.id, "role": attempt.role, "completed_at": now().isoformat(),
        "rounds": rounds,
        "overall": {"score": round(sum(r["score"] for r in rounds.values()), 1),
                    "total": round(sum(r["total"] for r in rounds.values()), 1)},
        "topics": table, "weak_topics": weak, "lost": lost, "suggested_skills": suggested,
        "summary": ("Weak in " + ", ".join(weak[:3]) + "." if weak else "No topic is below 50%."),
        "details": {"aptitude": ans["aptitude"], "machine": ans["coding"], "interview": ans["interview"]},
    }


def finish_if_done(db: Session, user: User, attempt: MockAttempt):
    if next_round(attempt) is not None:
        return
    report = build_report(attempt)
    attempt.result, attempt.status, attempt.completed_at = report, "completed", now()
    r = report["rounds"]
    log_event(db, college_id=user.college_id, action="mock.completed",
              summary=(f"Mock drive completed for {attempt.role}: aptitude {r['aptitude']['score']}/{r['aptitude']['total']}, "
                       f"machine {r['machine']['score']}/{r['machine']['total']}, interview {r['interview']['score']}/{r['interview']['total']}"),
              actor=user, subject=user, entity_type="mock_attempt", entity_id=attempt.id,
              details={"role": attempt.role, "rounds": r, "weak_topics": report["weak_topics"]})


# ---------- student ----------
class StartIn(BaseModel):
    role: str = Field(min_length=2, max_length=80)


class AptitudeIn(BaseModel):
    answers: list[int | None]


class Submission(BaseModel):
    code: str = Field(max_length=5000)
    results: list[bool]


class CodingIn(BaseModel):
    submissions: list[Submission]


class InterviewIn(BaseModel):
    answers: list[str]


@student_router.get("/roles")
def roles(user: User = Depends(student_only), db: Session = Depends(get_db)):
    return role_list(db, user.college_id)


@student_router.get("/mine")
def mine(user: User = Depends(student_only), db: Session = Depends(get_db)):
    rows = db.scalars(select(MockAttempt).where(MockAttempt.user_id == user.id)
                      .order_by(MockAttempt.started_at.desc()).limit(20)).all()
    return [{"id": a.id, "role": a.role, "status": a.status, "started_at": a.started_at,
             "completed_at": a.completed_at, "rounds": a.result["rounds"] if a.result else None} for a in rows]


@student_router.post("/start")
def start(data: StartIn, user: User = Depends(student_only), db: Session = Depends(get_db)):
    existing = db.scalar(select(MockAttempt).where(MockAttempt.user_id == user.id, MockAttempt.status == "in_progress"))
    if existing:
        return {"id": existing.id, "resumed": True}
    if data.role not in role_list(db, user.college_id):
        raise HTTPException(400, "Choose one of the listed roles")
    attempt = MockAttempt(user_id=user.id, college_id=user.college_id, role=data.role,
                          paper=build_paper(db, user, data.role), answers={}, started_at=now())
    db.add(attempt)
    db.flush()
    log_event(db, college_id=user.college_id, action="mock.started", summary=f"Mock drive started for {data.role}",
              actor=user, subject=user, entity_type="mock_attempt", entity_id=attempt.id)
    db.commit()
    return {"id": attempt.id, "resumed": False}


@student_router.get("/{attempt_id}")
def state(attempt_id: int, user: User = Depends(student_only), db: Session = Depends(get_db)):
    attempt = own_attempt(db, attempt_id, user)
    nxt = next_round(attempt) if attempt.status == "in_progress" else None
    return {"id": attempt.id, "role": attempt.role, "status": attempt.status, "next_round": nxt,
            "done": [r for r in ORDER if r in attempt.answers],
            "questions": public_questions(attempt.paper, nxt) if nxt else None}


@student_router.post("/{attempt_id}/aptitude")
def submit_aptitude(attempt_id: int, data: AptitudeIn, user: User = Depends(student_only), db: Session = Depends(get_db)):
    attempt = own_attempt(db, attempt_id, user)
    check_turn(attempt, "aptitude")
    paper = attempt.paper["aptitude"]
    if len(data.answers) != len(paper):
        raise HTTPException(400, "Please answer from the question list provided")
    items = []
    for q, a in zip(paper, data.answers):
        valid = a is not None and 0 <= a < len(q["options"])
        ok = valid and a == q["correct"]
        items.append({"topic": q["topic"], "text": q["text"], "your": q["options"][a] if valid else None,
                      "correct": q["options"][q["correct"]], "ok": ok, "marks": 1.0 if ok else 0.0, "max": 1.0})
    attempt.answers = {**attempt.answers, "aptitude": items}
    db.commit()
    return {"ok": True}


@student_router.post("/{attempt_id}/coding")
def submit_coding(attempt_id: int, data: CodingIn, user: User = Depends(student_only), db: Session = Depends(get_db)):
    attempt = own_attempt(db, attempt_id, user)
    check_turn(attempt, "coding")
    paper = attempt.paper["coding"]
    if len(data.submissions) != len(paper):
        raise HTTPException(400, "Submit an answer for every question")
    items = []
    for q, s in zip(paper, data.submissions):
        total = len(q["tests"])
        if len(s.results) != total:
            raise HTTPException(400, "Run the tests for every question before submitting")
        passed = sum(s.results)
        items.append({"topic": q["topic"], "text": q["text"], "passed": passed, "total": total,
                      "marks": round(q["marks"] * passed / total, 1), "max": float(q["marks"]), "code": s.code})
    attempt.answers = {**attempt.answers, "coding": items}
    db.commit()
    return {"ok": True}


@student_router.post("/{attempt_id}/interview")
def submit_interview(attempt_id: int, data: InterviewIn, user: User = Depends(student_only), db: Session = Depends(get_db)):
    attempt = own_attempt(db, attempt_id, user)
    check_turn(attempt, "interview")
    paper = attempt.paper["interview"]
    if len(data.answers) != len(paper):
        raise HTTPException(400, "Please answer every question")
    items = []
    for q, text in zip(paper, data.answers):
        text = text.strip()[:1500]
        marks, missed = score_keywords(text, q["keywords"], q["marks"])
        items.append({"topic": q["topic"], "text": q["text"], "answer": text, "marks": marks,
                      "max": float(q["marks"]), "missed": missed})
    attempt.answers = {**attempt.answers, "interview": items}
    finish_if_done(db, user, attempt)
    db.commit()
    return {"ok": True}


@student_router.get("/{attempt_id}/report")
def my_report(attempt_id: int, user: User = Depends(student_only), db: Session = Depends(get_db)):
    attempt = own_attempt(db, attempt_id, user)
    if not attempt.result:
        raise HTTPException(404, "Finish all three rounds to see the report")
    return attempt.result


# ---------- officer ----------
class QuestionIn(BaseModel):
    kind: Literal["aptitude", "coding", "interview"]
    topic: str = Field(min_length=2, max_length=60)
    role: str | None = Field(default=None, max_length=80)
    text: str = Field(min_length=10, max_length=1000)
    options: list[str] | None = None
    correct_index: int | None = None
    fn_name: str | None = Field(default=None, max_length=60, pattern=r"^[A-Za-z_][A-Za-z0-9_]*$")
    starter: str | None = Field(default=None, max_length=2000)
    tests: list[dict] | None = None
    keywords: list[str] | None = None

    @model_validator(mode="after")
    def check(self):
        if self.kind == "aptitude":
            if not self.options or len(self.options) != 4 or any(not o.strip() for o in self.options):
                raise ValueError("Aptitude questions need exactly 4 options")
            if self.correct_index not in (0, 1, 2, 3):
                raise ValueError("Choose which option is correct")
        elif self.kind == "coding":
            if not self.fn_name or not self.tests:
                raise ValueError("Coding questions need a function name and tests")
            if any("args" not in t or "expected" not in t or not isinstance(t["args"], list) for t in self.tests):
                raise ValueError("Each test needs an args list and an expected value")
        else:
            if not self.keywords or len([k for k in self.keywords if k.strip()]) < 3:
                raise ValueError("Interview questions need at least 3 keywords")
        return self


class ActiveIn(BaseModel):
    active: bool


@admin_router.get("/questions")
def list_questions(kind: str | None = None, officer: User = Depends(officer_only), db: Session = Depends(get_db)):
    query = select(MockQuestion).where(MockQuestion.college_id == officer.college_id)
    if kind:
        query = query.where(MockQuestion.kind == kind)
    rows = db.scalars(query.order_by(MockQuestion.kind, MockQuestion.topic, MockQuestion.id)).all()
    return [{"id": q.id, "kind": q.kind, "topic": q.topic, "role": q.role, "text": q.text, "active": q.active,
             "tests": len(q.tests) if q.tests else 0} for q in rows]


@admin_router.post("/questions", status_code=201)
def add_question(data: QuestionIn, officer: User = Depends(officer_only), db: Session = Depends(get_db)):
    q = MockQuestion(
        college_id=officer.college_id, kind=data.kind, topic=data.topic.strip(),
        role=(data.role or "").strip() or None if data.kind == "interview" else None,
        text=data.text.strip(), options=[o.strip() for o in data.options] if data.options else None,
        correct_index=data.correct_index, fn_name=data.fn_name,
        starter=data.starter or (f"def {data.fn_name}():\n    pass\n" if data.kind == "coding" else None),
        tests=data.tests, keywords=[k.strip() for k in data.keywords if k.strip()] if data.keywords else None,
    )
    db.add(q)
    db.flush()
    log_event(db, college_id=officer.college_id, action="mock.question_added",
              summary=f"Added a {q.kind} question to the mock drive bank ({q.topic})",
              actor=officer, entity_type="mock_question", entity_id=q.id)
    db.commit()
    return {"id": q.id}


@admin_router.put("/questions/{question_id}/active")
def set_active(question_id: int, data: ActiveIn, officer: User = Depends(officer_only), db: Session = Depends(get_db)):
    q = db.scalar(select(MockQuestion).where(MockQuestion.id == question_id, MockQuestion.college_id == officer.college_id))
    if not q:
        raise HTTPException(404, "Question not found")
    q.active = data.active
    log_event(db, college_id=officer.college_id, action="mock.question_toggled",
              summary=f"Mock drive question {q.id} {'enabled' if q.active else 'disabled'}",
              actor=officer, entity_type="mock_question", entity_id=q.id)
    db.commit()
    return {"active": q.active}


@admin_router.get("/attempts")
def list_attempts(officer: User = Depends(officer_only), db: Session = Depends(get_db)):
    rows = db.execute(
        select(MockAttempt, User).join(User, User.id == MockAttempt.user_id)
        .where(MockAttempt.college_id == officer.college_id)
        .order_by(MockAttempt.started_at.desc()).limit(200)).all()
    return [{"id": a.id, "student": u.full_name, "role": a.role, "status": a.status, "started_at": a.started_at,
             "rounds": a.result["rounds"] if a.result else None} for a, u in rows]


@admin_router.get("/attempts/{attempt_id}")
def attempt_report(attempt_id: int, officer: User = Depends(officer_only), db: Session = Depends(get_db)):
    attempt = db.scalar(select(MockAttempt).where(MockAttempt.id == attempt_id, MockAttempt.college_id == officer.college_id))
    if not attempt or not attempt.result:
        raise HTTPException(404, "Finished mock drive not found")
    student = db.get(User, attempt.user_id)
    log_event(db, college_id=officer.college_id, action="data.view_mock_report",
              summary="Officer viewed a student's mock drive report", actor=officer, subject=student,
              entity_type="mock_attempt", entity_id=attempt.id)
    db.commit()
    return {**attempt.result, "student": student.full_name}