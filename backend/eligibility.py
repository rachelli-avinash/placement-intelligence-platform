RANK = {"observed": 1, "evidence_linked": 2, "verified": 3}
LEVEL_NAME = {"observed": "Observed", "evidence_linked": "Evidence-linked", "verified": "Verified"}


def _check(rule, passed, message, expected, actual):
    return {"rule": rule, "passed": passed, "message": message, "expected": expected, "actual": actual}


def _skill_message(name, state, need, ok):
    needed = LEVEL_NAME[need]
    if ok:
        return f"{name} is {LEVEL_NAME[state]} (needs {needed} or higher)."
    if state is None:
        return f"{name} is not on your profile. Needs {needed} or higher."
    if state == "expired":
        return f"{name} proof has expired. Needs {needed} or higher."
    if state == "claimed":
        return f"{name} is only Claimed. Needs {needed} or higher."
    return f"{name} is {LEVEL_NAME[state]}. Needs {needed} or higher."


def evaluate(rules: dict, profile, skills: dict):
    """Returns (eligible, checks, inputs). Same rules + same inputs always give the same result."""
    def get(field):
        return getattr(profile, field, None) if profile else None

    inputs = {
        "cgpa": get("cgpa"), "backlogs": get("backlogs"), "branch": get("branch"),
        "batch_year": get("batch_year"), "skills": dict(skills),
    }
    checks = []

    need = rules.get("min_cgpa")
    if need is not None:
        have = inputs["cgpa"]
        if have is None:
            checks.append(_check("min_cgpa", False, "CGPA is not filled in on your profile.", need, None))
        else:
            ok = have >= need
            checks.append(_check("min_cgpa", ok,
                                 f"CGPA {have} {'meets' if ok else 'is below'} the minimum {need}.", need, have))

    limit = rules.get("max_backlogs")
    if limit is not None:
        have = inputs["backlogs"]
        if have is None:
            checks.append(_check("max_backlogs", False, "Backlogs are not filled in on your profile.", limit, None))
        else:
            ok = have <= limit
            checks.append(_check("max_backlogs", ok,
                                 f"{have} backlogs {'is within' if ok else 'exceeds'} the limit of {limit}.", limit, have))

    branches = rules.get("branches") or []
    if branches:
        have = inputs["branch"]
        ok = bool(have) and have.strip().lower() in [b.lower() for b in branches]
        checks.append(_check("branches", ok,
                             f"Branch {have or '(not filled in)'} {'is' if ok else 'is not'} allowed. Allowed: {', '.join(branches)}.",
                             branches, have))

    year = rules.get("batch_year")
    if year is not None:
        have = inputs["batch_year"]
        ok = have == year
        checks.append(_check("batch_year", ok,
                             f"Batch {have or '(not filled in)'} {'matches' if ok else 'does not match'} the required batch {year}.",
                             year, have))

    lookup = {name.lower(): state for name, state in skills.items()}
    for req in rules.get("required_skills") or []:
        state = lookup.get(req["name"].lower())
        ok = RANK.get(state, 0) >= RANK[req["min_state"]]
        checks.append(_check(f"skill:{req['name']}", ok,
                             _skill_message(req["name"], state, req["min_state"], ok),
                             req["min_state"], state))

    return all(c["passed"] for c in checks), checks, inputs