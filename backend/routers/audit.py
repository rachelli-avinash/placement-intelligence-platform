from fastapi import APIRouter, Depends, Query
from sqlalchemy import select, func, case
from sqlalchemy.orm import Session

from auditlog import GENESIS, compute_hash, entry_payload
from database import get_db
from deps import require_role
from models import User, AuditLog, Appeal, Drive, EligibilityDecision

router = APIRouter(prefix="/api", tags=["audit"])
officer_only = require_role("officer")
student_only = require_role("student")


def names_for(db: Session, ids) -> dict:
    ids = {i for i in ids if i}
    if not ids:
        return {}
    return {u.id: u.full_name for u in db.scalars(select(User).where(User.id.in_(ids)))}


@router.get("/audit")
def list_audit(
    limit: int = Query(30, ge=1, le=200),
    before_seq: int | None = None,
    action: str | None = None,
    subject_id: int | None = None,
    officer: User = Depends(officer_only),
    db: Session = Depends(get_db),
):
    query = select(AuditLog).where(AuditLog.college_id == officer.college_id)
    if before_seq:
        query = query.where(AuditLog.seq < before_seq)
    if action:
        query = query.where(AuditLog.action.startswith(action))
    if subject_id:
        query = query.where(AuditLog.subject_user_id == subject_id)
    rows = db.scalars(query.order_by(AuditLog.seq.desc()).limit(limit)).all()
    names = names_for(db, [r.actor_id for r in rows] + [r.subject_user_id for r in rows])
    return [
        {
            "seq": r.seq, "created_at": r.created_at, "action": r.action, "summary": r.summary,
            "actor_type": r.actor_type, "actor_role": r.actor_role, "agent_name": r.agent_name,
            "actor_name": names.get(r.actor_id), "subject_name": names.get(r.subject_user_id),
            "hash": r.hash[:12],
        }
        for r in rows
    ]


@router.get("/audit/verify")
def verify_chain(officer: User = Depends(officer_only), db: Session = Depends(get_db)):
    expected_prev, expected_seq, checked, after = GENESIS, 1, 0, 0
    while True:
        rows = db.scalars(
            select(AuditLog)
            .where(AuditLog.college_id == officer.college_id, AuditLog.seq > after)
            .order_by(AuditLog.seq).limit(500)
        ).all()
        if not rows:
            break
        for r in rows:
            problem = None
            if r.seq != expected_seq:
                problem = "An entry is missing from the chain."
            elif r.prev_hash != expected_prev:
                problem = "The link to the previous entry is broken."
            elif compute_hash(r.prev_hash, entry_payload(r)) != r.hash:
                problem = "This entry's contents were changed after it was written."
            if problem:
                return {"ok": False, "checked": checked, "first_bad_seq": r.seq, "problem": problem}
            expected_prev, expected_seq, checked = r.hash, expected_seq + 1, checked + 1
        after = rows[-1].seq
    return {"ok": True, "checked": checked, "head_hash": expected_prev if checked else None}


@router.get("/approvals")
def approvals(officer: User = Depends(officer_only), db: Session = Depends(get_db)):
    pending = db.execute(
        select(Appeal, User, Drive)
        .join(User, User.id == Appeal.user_id)
        .join(Drive, Drive.id == Appeal.drive_id)
        .where(Appeal.college_id == officer.college_id, Appeal.status == "pending")
        .order_by(Appeal.created_at)
    ).all()
    drafts = db.execute(
        select(
            EligibilityDecision.drive_id,
            func.count(),
            func.sum(case((EligibilityDecision.eligible, 1), else_=0)),
        )
        .where(EligibilityDecision.college_id == officer.college_id, EligibilityDecision.status == "draft")
        .group_by(EligibilityDecision.drive_id)
    ).all()
    drives = {
        d.id: d for d in db.scalars(select(Drive).where(Drive.id.in_([row[0] for row in drafts] or [0])))
    }
    return {
        "appeals": [
            {"appeal_id": a.id, "drive_id": d.id, "company_name": d.company_name,
             "student": u.full_name, "reason": a.reason, "created_at": a.created_at}
            for a, u, d in pending
        ],
        "unpublished": [
            {"drive_id": did, "company_name": drives[did].company_name, "role_title": drives[did].role_title,
             "drafts": total, "eligible": int(eligible or 0)}
            for did, total, eligible in drafts if did in drives
        ],
    }


@router.get("/audit/mine")
def my_activity(limit: int = Query(50, ge=1, le=200), user: User = Depends(student_only), db: Session = Depends(get_db)):
    rows = db.scalars(
        select(AuditLog)
        .where(AuditLog.college_id == user.college_id, AuditLog.subject_user_id == user.id)
        .order_by(AuditLog.seq.desc()).limit(limit)
    ).all()
    return [
        {"seq": r.seq, "created_at": r.created_at, "action": r.action, "summary": r.summary,
         "actor_type": r.actor_type, "actor_role": r.actor_role, "agent_name": r.agent_name}
        for r in rows
    ]