import hashlib
import json
from datetime import datetime, timezone

from sqlalchemy import select, text
from sqlalchemy.orm import Session

from models import AuditLog

GENESIS = "0" * 64
LOCK_NAMESPACE = 7001


def entry_payload(row: AuditLog) -> dict:
    """Every field that the hash protects."""
    return {
        "college_id": row.college_id,
        "seq": row.seq,
        "created_at": row.created_at.astimezone(timezone.utc).isoformat(),
        "actor_id": row.actor_id,
        "actor_type": row.actor_type,
        "actor_role": row.actor_role,
        "agent_name": row.agent_name,
        "action": row.action,
        "entity_type": row.entity_type,
        "entity_id": row.entity_id,
        "subject_user_id": row.subject_user_id,
        "summary": row.summary,
        "details": row.details,
    }


def compute_hash(prev_hash: str, payload: dict) -> str:
    body = json.dumps(payload, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256((prev_hash + body).encode("utf-8")).hexdigest()


def log_event(
    db: Session, *, college_id, action, summary,
    actor=None, actor_type="user", agent_name=None, subject=None,
    entity_type=None, entity_id=None, details=None,
):
    """Add one entry to the college's chain. Call it BEFORE db.commit(), in the same transaction."""
    db.flush()  # our session has autoflush off, so push pending changes first
    # One writer per college at a time, otherwise two requests could fork the chain
    db.execute(
        text("SELECT pg_advisory_xact_lock(CAST(:ns AS integer), CAST(:cid AS integer))"),
        {"ns": LOCK_NAMESPACE, "cid": college_id},
    )
    last = db.scalar(
        select(AuditLog).where(AuditLog.college_id == college_id).order_by(AuditLog.seq.desc()).limit(1)
    )
    row = AuditLog(
        college_id=college_id,
        seq=(last.seq + 1) if last else 1,
        created_at=datetime.now(timezone.utc),
        actor_id=actor.id if actor else None,
        actor_type=actor_type,
        actor_role=actor.role if actor else None,
        agent_name=agent_name,
        action=action,
        entity_type=entity_type,
        entity_id=entity_id,
        subject_user_id=subject.id if subject else None,
        summary=summary,
        details=details or {},
        prev_hash=last.hash if last else GENESIS,
    )
    row.hash = compute_hash(row.prev_hash, entry_payload(row))
    db.add(row)
    return row