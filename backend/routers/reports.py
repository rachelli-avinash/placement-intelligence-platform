from collections import Counter, defaultdict
from datetime import datetime, timezone
from io import BytesIO
from statistics import mean, median
from xml.sax.saxutils import escape

from fastapi import APIRouter, Depends
from fastapi.responses import Response
from openpyxl import Workbook
from openpyxl.styles import Font
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle
from sqlalchemy import select
from sqlalchemy.orm import Session

from auditlog import log_event
from database import get_db
from deps import require_role
from models import (User, College, StudentProfile, Skill, JobProfile, LearningPath, Drive,
                    DriveCandidate, HigherStudy, MockAttempt)

router = APIRouter(prefix="/api", tags=["reports"])
officer_only = require_role("officer")

XLSX = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
NOTE = ("Placed = students with at least one recorded offer. CTC is in lakh per annum, taken from offers recorded by "
        "the placement officer. Check these figures against your institution's records and the current NAAC/NIRF "
        "templates before submitting them.")


def pct(a, b):
    return round(100 * a / b, 1) if b else None


def branch_of(p):
    return (p.branch or "").strip().upper() if p and p.branch and p.branch.strip() else "Not set"


def cohort(db: Session, college_id: int, batch, branch):
    students = db.scalars(select(User).where(User.college_id == college_id, User.role == "student")
                          .order_by(User.full_name)).all()
    profiles = {p.user_id: p for p in db.scalars(select(StudentProfile).where(StudentProfile.college_id == college_id))}
    out = []
    for s in students:
        p = profiles.get(s.id)
        if batch and (not p or p.batch_year != batch):
            continue
        if branch and branch_of(p).upper() != branch.upper():
            continue
        out.append(s)
    return out, profiles


def placement_data(db: Session, college_id: int, ids: set):
    cands = [c for c in db.scalars(select(DriveCandidate).where(DriveCandidate.college_id == college_id))
             if c.user_id in ids]
    higher = {h.user_id for h in db.scalars(select(HigherStudy).where(HigherStudy.college_id == college_id))
              if h.user_id in ids}
    placed = {c.user_id for c in cands if c.stage == "offered"}
    best = {}
    for c in cands:
        if c.stage == "offered" and c.ctc_lpa:
            best[c.user_id] = max(best.get(c.user_id, 0), c.ctc_lpa)
    return cands, higher, placed, best


def figures(ids: set, higher: set, placed: set, best: dict):
    n, p, h = len(ids), ids & placed, ids & higher
    ctcs = [best[i] for i in p if i in best]
    return {
        "students": n, "placed": len(p), "higher_studies": len(h),
        "placement_rate": pct(len(p), n),
        "placement_rate_excl_higher": pct(len(p), n - len(h - p)),
        "median_ctc": round(median(ctcs), 2) if ctcs else None,
        "average_ctc": round(mean(ctcs), 2) if ctcs else None,
        "highest_ctc": round(max(ctcs), 2) if ctcs else None,
    }


def compute_dashboard(db: Session, officer: User, batch, branch):
    cid = officer.college_id
    students, profiles = cohort(db, cid, batch, branch)
    ids = {s.id for s in students}
    cands, higher, placed, best = placement_data(db, cid, ids)
    main = figures(ids, higher, placed, best)

    drives = {d.id: d for d in db.scalars(select(Drive).where(Drive.college_id == cid))}
    shortlisted = [c for c in cands if c.shortlisted_at]
    offers = [c for c in cands if c.stage == "offered"]
    days = [max(0.0, (c.shortlisted_at - drives[c.drive_id].starts_at).total_seconds() / 86400)
            for c in shortlisted if c.drive_id in drives]

    verified, state_of, names = defaultdict(set), {}, {}
    for uid, name, state in db.execute(select(Skill.user_id, Skill.name, Skill.state).where(Skill.college_id == cid)):
        names[name.lower()] = name
        state_of[(uid, name.lower())] = state
        if state == "verified" and uid in ids:
            verified[uid].add(name.lower())

    demand = Counter()
    for job in db.scalars(select(JobProfile).where(JobProfile.college_id == cid, JobProfile.status == "approved")):
        for s in job.required_skills:
            demand[s["name"].lower()] += 1
            names.setdefault(s["name"].lower(), s["name"])
    req = set(demand)
    coverage = round(100 * mean(len(verified[i] & req) / len(req) for i in ids), 1) if req and ids else None

    closed = total = 0
    for lp in db.scalars(select(LearningPath).where(LearningPath.college_id == cid)):
        if lp.user_id in ids:
            for it in lp.items:
                total += 1
                closed += int(state_of.get((lp.user_id, it["skill"].lower())) == "verified")

    if demand:
        top = [k for k, _ in demand.most_common(8)]
    else:
        top = [k for k, _ in Counter(n for i in ids for n in verified[i]).most_common(8)]
    by_branch = defaultdict(list)
    for s in students:
        by_branch[branch_of(profiles.get(s.id))].append(s.id)
    heat = [{"branch": b, "n": len(m),
             "cells": [{"skill": names.get(k, k), "pct": round(100 * sum(k in verified[i] for i in m) / len(m))} for k in top]}
            for b, m in sorted(by_branch.items())]

    return {
        **main,
        "shortlisted": len(shortlisted), "offers": len(offers),
        "shortlist_to_offer": pct(len(offers), len(shortlisted)),
        "time_to_shortlist_days": round(mean(days), 1) if days else None,
        "verified_coverage": coverage,
        "gap_closure": {"closed": closed, "total": total, "rate": pct(closed, total)},
        "recruiter_engagement": None,
        "heatmap": {"skills": [names.get(k, k) for k in top], "rows": heat},
        "branch_options": sorted({branch_of(p) for p in profiles.values()}),
        "batch_options": sorted({p.batch_year for p in profiles.values() if p.batch_year}),
    }


@router.get("/dashboard")
def dashboard(batch_year: int | None = None, branch: str | None = None,
              officer: User = Depends(officer_only), db: Session = Depends(get_db)):
    return compute_dashboard(db, officer, batch_year, branch)


@router.get("/dashboard/mock")
def mock_dashboard(batch_year: int | None = None, branch: str | None = None,
                   officer: User = Depends(officer_only), db: Session = Depends(get_db)):
    cid = officer.college_id
    students, _ = cohort(db, cid, batch_year, branch)
    ids = {s.id for s in students}
    attempts = [a for a in db.scalars(select(MockAttempt).where(
        MockAttempt.college_id == cid, MockAttempt.status == "completed").order_by(MockAttempt.completed_at))
        if a.user_id in ids and a.result]

    rounds = {}
    for key in ("aptitude", "machine", "interview"):
        vals = [a.result["rounds"][key]["score"] / a.result["rounds"][key]["total"]
                for a in attempts if a.result["rounds"][key]["total"] > 0]
        rounds[key] = round(100 * mean(vals), 1) if vals else None

    per_user = defaultdict(list)
    for a in attempts:
        per_user[a.user_id].append(a)
    latest = {uid: lst[-1] for uid, lst in per_user.items()}
    weak = Counter(t for a in latest.values() for t in a.result["weak_topics"])
    top_weak = [{"topic": t, "students": c, "pct": round(100 * c / len(latest))} for t, c in weak.most_common(5)]

    def overall(a):
        return 100 * a.result["overall"]["score"] / a.result["overall"]["total"]

    pairs = [(overall(l[0]), overall(l[-1])) for l in per_user.values() if len(l) >= 2]
    before_after = {"students": len(pairs),
                    "avg_first": round(mean(p[0] for p in pairs), 1) if pairs else None,
                    "avg_latest": round(mean(p[1] for p in pairs), 1) if pairs else None}

    verified_ids = set(db.scalars(select(Skill.user_id).where(Skill.college_id == cid, Skill.state == "verified")))
    suggestions = []
    for s in students:
        reasons = []
        a = latest.get(s.id)
        if a and overall(a) < 50:
            reasons.append(f"Latest mock drive score is {round(overall(a))}%")
        if s.id not in verified_ids:
            reasons.append("No verified skills yet")
        if reasons:
            suggestions.append({"user_id": s.id, "full_name": s.full_name, "reasons": reasons})

    log_event(db, college_id=cid, action="data.view_support_list",
              summary=f"Officer opened the list of students who may need support ({len(suggestions)} suggested)",
              actor=officer, entity_type="report")
    db.commit()
    return {"attempts": len(attempts), "students_with_attempts": len(latest), "round_avg_pct": rounds,
            "top_weak_topics": top_weak, "before_after": before_after, "suggestions": suggestions[:50],
            "note": "These are suggestions for you to review. No student is labelled or told anything automatically."}


# ---------- exports ----------
def accreditation_data(db: Session, officer: User, batch):
    students, profiles = cohort(db, officer.college_id, batch, None)
    ids = {s.id for s in students}
    _, higher, placed, best = placement_data(db, officer.college_id, ids)
    groups = defaultdict(set)
    for s in students:
        groups[branch_of(profiles.get(s.id))].add(s.id)
    college = db.get(College, officer.college_id)
    return {
        "college": college.name, "batch": batch, "generated": datetime.now(timezone.utc).strftime("%d %b %Y"),
        "overall": figures(ids, higher, placed, best),
        "branches": [{"branch": b, **figures(m, higher, placed, best)} for b, m in sorted(groups.items())],
    }


HEAD = ["Branch", "Students", "Placed", "Higher studies", "Placed %", "Placed % (excl. higher studies)",
        "Median CTC (LPA)", "Average CTC (LPA)", "Highest CTC (LPA)"]


def table_row(label, f):
    vals = [f["students"], f["placed"], f["higher_studies"], f["placement_rate"], f["placement_rate_excl_higher"],
            f["median_ctc"], f["average_ctc"], f["highest_ctc"]]
    return [label] + ["-" if v is None else v for v in vals]


def accreditation_rows(data):
    return [table_row("All branches", data["overall"])] + [table_row(b["branch"], b) for b in data["branches"]]


def build_xlsx(sheets: dict, title_lines: list) -> bytes:
    wb = Workbook()
    wb.remove(wb.active)
    for name, rows in sheets.items():
        ws = wb.create_sheet(name[:31])
        for line in title_lines:
            ws.append(line)
        ws.append([])
        start = ws.max_row + 1
        for r in rows:
            ws.append(r)
        for cell in ws[start]:
            cell.font = Font(bold=True)
        for col in ws.columns:
            ws.column_dimensions[col[0].column_letter].width = 22
    buf = BytesIO()
    wb.save(buf)
    return buf.getvalue()


def attach(content: bytes, media: str, filename: str):
    return Response(content=content, media_type=media,
                    headers={"Content-Disposition": f'attachment; filename="{filename}"'})


@router.get("/reports/accreditation.xlsx")
def accreditation_xlsx(batch_year: int | None = None, officer: User = Depends(officer_only),
                       db: Session = Depends(get_db)):
    data = accreditation_data(db, officer, batch_year)
    content = build_xlsx(
        {"Placement summary": [HEAD] + accreditation_rows(data)},
        [[data["college"]], ["Batch", batch_year or "All"], ["Generated", data["generated"]], [NOTE]])
    log_event(db, college_id=officer.college_id, action="report.exported",
              summary="Accreditation report exported (Excel)", actor=officer, entity_type="report")
    db.commit()
    return attach(content, XLSX, "placement_report.xlsx")


@router.get("/reports/accreditation.pdf")
def accreditation_pdf(batch_year: int | None = None, officer: User = Depends(officer_only),
                      db: Session = Depends(get_db)):
    data = accreditation_data(db, officer, batch_year)
    st = getSampleStyleSheet()
    small = ParagraphStyle("small", parent=st["BodyText"], fontSize=8, leading=10)
    buf = BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=landscape(A4), title="Placement report")
    table = Table([[Paragraph(h, small) for h in HEAD]] + [[str(c) for c in r] for r in accreditation_rows(data)],
                  repeatRows=1)
    table.setStyle(TableStyle([("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
                               ("BACKGROUND", (0, 0), (-1, 0), colors.lightgrey),
                               ("FONTSIZE", (0, 1), (-1, -1), 8)]))
    doc.build([
        Paragraph(escape(data["college"]), st["Title"]),
        Paragraph(f"Placement and career outcomes | Batch: {batch_year or 'All'} | Generated {data['generated']}", st["Heading3"]),
        Spacer(1, 12), table, Spacer(1, 12), Paragraph(escape(NOTE), small)])
    log_event(db, college_id=officer.college_id, action="report.exported",
              summary="Accreditation report exported (PDF)", actor=officer, entity_type="report")
    db.commit()
    return attach(buf.getvalue(), "application/pdf", "placement_report.pdf")


@router.get("/reports/cohort.xlsx")
def cohort_xlsx(batch_year: int | None = None, branch: str | None = None,
                officer: User = Depends(officer_only), db: Session = Depends(get_db)):
    d = compute_dashboard(db, officer, batch_year, branch)
    metrics = [["Metric", "Value"], ["Students", d["students"]], ["Placed", d["placed"]],
               ["Placement rate %", d["placement_rate"]], ["Verified skill coverage %", d["verified_coverage"]],
               ["Skill-gap closure %", d["gap_closure"]["rate"]], ["Shortlisted", d["shortlisted"]],
               ["Offers", d["offers"]], ["Shortlist-to-offer %", d["shortlist_to_offer"]],
               ["Time-to-shortlist (days)", d["time_to_shortlist_days"]]]
    heat = [["Branch", "Students"] + d["heatmap"]["skills"]] + [
        [r["branch"], r["n"]] + [c["pct"] for c in r["cells"]] for r in d["heatmap"]["rows"]]
    content = build_xlsx({"Metrics": metrics, "Skill heatmap (% verified)": heat},
                         [["Cohort report"], ["Batch", batch_year or "All"], ["Branch", branch or "All"]])
    log_event(db, college_id=officer.college_id, action="report.exported",
              summary="Cohort report exported (Excel)", actor=officer, entity_type="report")
    db.commit()
    return attach(content, XLSX, "cohort_report.xlsx")