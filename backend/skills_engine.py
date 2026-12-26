from datetime import datetime, timedelta, timezone

from sqlalchemy import select, delete
from sqlalchemy.orm import Session
from auditlog import log_event

from models import Skill, Evidence, SkillEvidence, SkillAttestation, User
from taxonomy import TAXONOMY, keyword_pattern

VALID_DAYS = 365
LINKED_MIN_REPOS = 2
LINKED_MIN_BYTES = 5_000
VERIFIED_MIN_REPOS = 3
VERIFIED_MIN_BYTES = 20_000

BASE_CONFIDENCE = {"claimed": 0.0, "observed": 0.25, "evidence_linked": 0.5, "verified": 0.8, "expired": 0.3}


def _now():
    return datetime.now(timezone.utc)


def _parse(ts):
    return datetime.fromisoformat(ts.replace("Z", "+00:00")) if ts else None


def _signals(entry, repos):
    """Repositories that show this skill, with how much code and whether a keyword matched."""
    pattern = keyword_pattern(entry["keywords"])
    found = []
    for repo in repos:
        languages = repo.data.get("languages") or {}
        code_bytes = sum(languages.get(lang, 0) for lang in entry["languages"])
        text = f"{repo.title} {repo.data.get('description') or ''}".lower().replace("_", " ")
        keyword = bool(pattern and pattern.search(text))
        if code_bytes > 0 or keyword:
            found.append({
                "evidence": repo,
                "bytes": code_bytes,
                "keyword": keyword,
                "pushed": _parse(repo.data.get("pushed_at")),
            })
    return found


def _confidence(state, total_bytes, attestation_active):
    value = BASE_CONFIDENCE[state]
    if state in ("observed", "evidence_linked", "verified"):
        value += 0.15 * min(total_bytes / VERIFIED_MIN_BYTES, 1)
    if attestation_active:
        value = max(value, 0.9)
    return round(min(value, 0.95), 2)


def _reason(state, found, total_bytes, latest, expires, attestation, officer_name):
    if state == "claimed":
        return "No evidence yet. Connect GitHub or ask a mentor to attest."
    parts = []
    if found:
        repo_word = "repository" if len(found) == 1 else "repositories"
        if total_bytes:
            parts.append(f"Found in {len(found)} {repo_word} ({round(total_bytes / 1024, 1)} KB of code).")
        else:
            parts.append(f"Mentioned in {len(found)} {repo_word} (name or description only, no code).")
    if latest:
        parts.append(f"Latest activity {latest:%d %b %Y}.")
    if attestation:
        parts.append(f"Mentor attestation by {officer_name} on {attestation.attested_at:%d %b %Y}.")
    if state == "observed":
        parts.append("Needs 2 repositories or 5 KB of code to become evidence-linked.")
    elif state == "evidence_linked":
        parts.append("Needs code in 3 repositories (20 KB) or a mentor attestation to become verified.")
    elif state == "verified":
        parts.append(f"Valid until {expires:%d %b %Y}.")
    elif state == "expired":
        parts.append(f"Proof expired on {expires:%d %b %Y}. Add recent work or ask for re-attestation.")
    return " ".join(parts)


def _log(db, user, action, summary, skill, details):
    log_event(db, college_id=user.college_id, action=action, summary=summary,
              actor_type="agent", agent_name="Skill verification agent", subject=user,
              entity_type="skill", entity_id=skill.id, details=details)


def evaluate_user_skills(db: Session, user: User) -> None:
    """Recompute state, confidence, reason and evidence links for every skill of one student."""
    db.flush()  # our session has autoflush off, so push pending changes first
    now = _now()

    repos = db.scalars(select(Evidence).where(
        Evidence.user_id == user.id, Evidence.source == "github", Evidence.kind == "repo"
    )).all()
    skills = {s.name.lower(): s for s in db.scalars(select(Skill).where(Skill.user_id == user.id))}

    # 1. Skills the system can see in the code, even if the student never typed them
    signals = {}
    for entry in TAXONOMY:
        key = entry["name"].lower()
        found = _signals(entry, repos)
        if found:
            signals[key] = (entry, found)
            if key not in skills:
                skill = Skill(user_id=user.id, college_id=user.college_id,
                              name=entry["name"], state="observed", source="detected")
                db.add(skill)
                skills[key] = skill
    db.flush()

    db.execute(delete(SkillEvidence).where(SkillEvidence.user_id == user.id))

    # 2. Decide the state of every skill
    for key, skill in list(skills.items()):
        entry, found = signals.get(key, (None, []))
        attestation = db.scalar(
            select(SkillAttestation)
            .where(SkillAttestation.skill_id == skill.id, SkillAttestation.revoked_at.is_(None))
            .order_by(SkillAttestation.attested_at.desc())
        )

        if not found and not attestation and skill.source == "detected":
            _log(db, user, "skill.removed", f"{skill.name}: removed (no evidence left)",
                 skill, {"was": skill.state})
            db.delete(skill)  # its evidence is gone (e.g. GitHub disconnected)
            continue

        repo_count = len(found)
        code_repos = sum(1 for x in found if x["bytes"] > 0)
        total_bytes = sum(x["bytes"] for x in found)
        pushes = [x["pushed"] for x in found if x["pushed"]]
        latest = max(pushes) if pushes else None

        strong = code_repos >= VERIFIED_MIN_REPOS and total_bytes >= VERIFIED_MIN_BYTES and latest is not None
        linked = repo_count >= LINKED_MIN_REPOS or total_bytes >= LINKED_MIN_BYTES

        proofs = []  # (proof_date, expires_at)
        if strong:
            proofs.append((latest, latest + timedelta(days=VALID_DAYS)))
        if attestation:
            proofs.append((attestation.attested_at, attestation.expires_at))

        proof_date = expires = None
        attestation_active = bool(attestation and attestation.expires_at > now)
        if proofs:
            proof_date, expires = max(proofs, key=lambda p: p[1])
            state = "verified" if expires > now else "expired"
        elif linked:
            state = "evidence_linked"
        elif repo_count:
            state = "observed"
        else:
            state = "claimed"

        officer = db.get(User, attestation.attested_by) if attestation else None
        old_state, first_time = skill.state, skill.evaluated_at is None
        skill.state = state
        skill.confidence = _confidence(state, total_bytes, attestation_active) if state != "claimed" else 0.0
        skill.reason = _reason(state, found, total_bytes, latest, expires, attestation,
                               officer.full_name if officer else "")
        skill.proof_date = proof_date
        skill.expires_at = expires
        skill.evaluated_at = now

        if first_time and skill.source == "detected":
            _log(db, user, "skill.detected", f"{skill.name}: detected from code ({state})",
                 skill, {"state": state, "confidence": skill.confidence})
        elif old_state != state:
            _log(db, user, "skill.state_changed", f"{skill.name}: {old_state} to {state}",
                 skill, {"from": old_state, "to": state, "confidence": skill.confidence, "reason": skill.reason})

        for x in found:
            db.add(SkillEvidence(
                skill_id=skill.id, evidence_id=x["evidence"].id, user_id=user.id,
                college_id=user.college_id, detail={"bytes": x["bytes"], "keyword": x["keyword"]},
            ))
    db.flush()