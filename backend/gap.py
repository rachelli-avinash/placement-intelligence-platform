from taxonomy import TAXONOMY

CREDIT = {"verified": 1.0, "evidence_linked": 0.6, "observed": 0.3, "expired": 0.3, "claimed": 0.0}
WEIGHT = {"must": 2, "nice": 1}

MESSAGE = {
    None: "Not on your profile yet.",
    "claimed": "Claimed, but no proof yet, so it counts as 0.",
    "observed": "Observed in your code. Counts 30%.",
    "evidence_linked": "Linked to evidence. Counts 60%.",
    "verified": "Verified. Counts 100%.",
    "expired": "Proof expired. Counts 30% until you refresh it.",
}

PROOF_HINT = {
    "code": "Push real code in this language to public repositories. Verified needs code in 3 repositories "
            "(about 20 KB) with recent activity, or a mentor attestation.",
    "keyword": "The system only detects this from repository names and descriptions, so Verified needs a "
               "mentor attestation. Build a project, describe it clearly in the repo, then ask your officer to review it.",
    "other": "This is not detected automatically. Ask a mentor or your officer to attest after a short walkthrough.",
}


def skill_kind(name: str) -> str:
    low = name.lower()
    for entry in TAXONOMY:
        if entry["name"].lower() == low:
            return "code" if entry["languages"] else "keyword"
    return "other"


def match_job(required: list, skills: dict):
    """skills = {lowercase name: state}. Returns (percent, per-skill rows)."""
    rows, total, earned = [], 0, 0.0
    for req in required:
        importance = req.get("importance", "must")
        state = skills.get(req["name"].lower())
        weight = WEIGHT.get(importance, 2)
        total += weight
        earned += weight * CREDIT.get(state, 0.0)
        rows.append({
            "skill": req["name"], "importance": importance, "state": state,
            "closed": state == "verified", "message": MESSAGE.get(state, MESSAGE[None]),
        })
    percent = round(100 * earned / total) if total else 0
    return percent, rows