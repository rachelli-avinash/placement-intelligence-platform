from io import BytesIO
from xml.sax.saxutils import escape
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer


def build_resume(user, profile, projects, certificates, skills) -> bytes:
    e = lambda text: escape(text or "")
    st = getSampleStyleSheet()
    buf = BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=A4, title=f"{user.full_name} - Resume")

    story = [Paragraph(e(user.full_name), st["Title"])]

    contact = [user.email, profile.phone]
    if profile.github_username:
        contact.append(f"GitHub: {profile.github_username}")
    if profile.leetcode_username:
        contact.append(f"LeetCode: {profile.leetcode_username}")
    story.append(Paragraph(e(" | ".join(x for x in contact if x)), st["Normal"]))

    academic = []
    if profile.roll_no:
        academic.append(f"Roll no: {profile.roll_no}")
    if profile.branch:
        academic.append(profile.branch)
    if profile.batch_year:
        academic.append(f"Batch {profile.batch_year}")
    if profile.cgpa is not None:
        academic.append(f"CGPA {profile.cgpa}")
    academic.append(f"Backlogs: {profile.backlogs}")
    story.append(Paragraph(e(" | ".join(academic)), st["Normal"]))

    if profile.bio:
        story += [Spacer(1, 10), Paragraph("Summary", st["Heading2"]), Paragraph(e(profile.bio), st["Normal"])]

    if skills:
        story += [Spacer(1, 10), Paragraph("Skills", st["Heading2"])]
        story.append(Paragraph(e(", ".join(f"{s.name} ({s.state})" for s in skills)), st["Normal"]))

    if projects:
        story += [Spacer(1, 10), Paragraph("Projects", st["Heading2"])]
        for p in projects:
            story.append(Paragraph(f"<b>{e(p.title)}</b>", st["Normal"]))
            if p.tech_stack:
                story.append(Paragraph(f"Tech: {e(p.tech_stack)}", st["Normal"]))
            if p.description:
                story.append(Paragraph(e(p.description), st["Normal"]))
            if p.repo_url:
                story.append(Paragraph(e(p.repo_url), st["Normal"]))
            story.append(Spacer(1, 6))

    if certificates:
        story += [Spacer(1, 10), Paragraph("Certificates", st["Heading2"])]
        for c in certificates:
            line = c.title + (f" - {c.issuer}" if c.issuer else "") + (f" ({c.issue_date})" if c.issue_date else "")
            story.append(Paragraph(e(line), st["Normal"]))

    doc.build(story)
    return buf.getvalue()