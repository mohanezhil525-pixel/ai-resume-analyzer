"""Build a downloadable PDF report from a saved analysis."""

from __future__ import annotations

from datetime import datetime, timezone
from io import BytesIO
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

NAVY = colors.HexColor("#0B2142")
NAVY_LIGHT = colors.HexColor("#123A6B")
BLUE = colors.HexColor("#1D4ED8")
INK = colors.HexColor("#16233B")
MUTED = colors.HexColor("#5B6B82")
LINE = colors.HexColor("#DCE5F0")
SOFT_BG = colors.HexColor("#F4F7FB")
GREEN = colors.HexColor("#047857")
AMBER = colors.HexColor("#B45309")
RED = colors.HexColor("#B91C1C")

PRIORITY_COLORS = {"High": RED, "Medium": AMBER, "Low": BLUE}
STATUS_COLORS = {"pass": GREEN, "partial": AMBER, "miss": RED}
STATUS_LABELS = {"pass": "PASS", "partial": "PARTIAL", "miss": "MISSING"}
LABEL_COLORS = {"Excellent": GREEN, "Strong": BLUE, "Developing": AMBER, "Needs work": RED}

PAGE_WIDTH = A4[0] - 84  # A4 width minus left and right margins (42pt each)


def _safe(value) -> str:
    """Convert text to characters the built-in PDF fonts can show."""
    return str(value if value is not None else "").encode("cp1252", "replace").decode("cp1252")


def _markup(value) -> str:
    return escape(_safe(value))


def _style(name: str, **kwargs) -> ParagraphStyle:
    base = {
        "fontName": "Helvetica",
        "fontSize": 9.6,
        "leading": 13.6,
        "textColor": INK,
        "spaceAfter": 4,
    }
    base.update(kwargs)
    return ParagraphStyle(name, **base)


def _the_styles() -> dict[str, ParagraphStyle]:
    return {
        "title": _style("ReportTitle", fontName="Helvetica-Bold", fontSize=23, leading=27, textColor=NAVY, spaceAfter=3),
        "subtitle": _style("ReportSubtitle", fontSize=9.2, leading=12.5, textColor=MUTED, spaceAfter=2),
        "section": _style("ReportSection", fontName="Helvetica-Bold", fontSize=13, leading=16, textColor=NAVY, spaceBefore=13, spaceAfter=5),
        "subsection": _style("ReportSubsection", fontName="Helvetica-Bold", fontSize=10, leading=13.5, textColor=NAVY, spaceBefore=6, spaceAfter=2),
        "body": _style("ReportBody"),
        "body_tight": _style("ReportBodyTight", spaceAfter=2),
        "small": _style("ReportSmall", fontSize=8.5, leading=11.8, textColor=MUTED, spaceAfter=3),
        "note": _style("ReportNote", fontSize=8.6, leading=12, textColor=MUTED, spaceAfter=2),
        "cell": _style("ReportCell", fontSize=8.9, leading=12, spaceAfter=0),
        "cell_bold": _style("ReportCellBold", fontName="Helvetica-Bold", fontSize=8.9, leading=12, textColor=NAVY, spaceAfter=0),
        "cell_small": _style("ReportCellSmall", fontSize=8.4, leading=11.4, textColor=INK, spaceAfter=0),
        "header": _style("ReportHeader", fontName="Helvetica-Bold", fontSize=8.2, leading=10.5, textColor=MUTED, spaceAfter=0),
        "card_big": _style("CardBig", fontName="Helvetica-Bold", fontSize=34, leading=37, textColor=colors.white, spaceAfter=1),
        "card_title": _style("CardTitle", fontName="Helvetica-Bold", fontSize=11.8, leading=15, textColor=colors.white, spaceAfter=2),
        "card_text": _style("CardText", fontSize=8.6, leading=12, textColor=colors.HexColor("#DCE9FF"), spaceAfter=0),
        "suggestion_title": _style("SuggestionTitle", fontName="Helvetica-Bold", fontSize=9.8, leading=13.5, textColor=NAVY, spaceBefore=5, spaceAfter=1),
        "suggestion_text": _style("SuggestionText", fontSize=9.1, leading=13, leftIndent=12, spaceAfter=3),
        "mono": _style("ExtractedText", fontSize=8.1, leading=11.4, textColor=INK, spaceAfter=0),
    }


def _footer(canvas, doc) -> None:
    canvas.saveState()
    width, _height = A4
    canvas.setStrokeColor(LINE)
    canvas.setLineWidth(0.6)
    canvas.line(42, 35, width - 42, 35)
    canvas.setFont("Helvetica", 7.3)
    canvas.setFillColor(MUTED)
    canvas.drawString(42, 24, "AI Resume Analyzer  |  Rule-based report")
    canvas.drawRightString(width - 42, 24, f"Page {doc.page}")
    canvas.restoreState()


def _list_text(items: list[dict] | list[str], empty: str = "None found.") -> str:
    if not items:
        return empty
    names = [item["name"] if isinstance(item, dict) else str(item) for item in items]
    return ", ".join(names)


def _job_match_summary(job_match: dict) -> tuple[str, str, str]:
    if not job_match.get("provided"):
        return "Not checked", "Job match not checked", "Paste a job description in the dashboard to compare skills."
    method = job_match.get("method", "none")
    pct = job_match.get("compatibility", 0)
    if method == "none":
        return "—", "No match data", "No recognizable skills or key terms were found in the job description."
    label = "key terms" if method == "keywords" else "skills"
    return (
        f"{pct}%",
        f"Job compatibility · {pct}%",
        f"{job_match.get('matched_count', 0)} of {job_match.get('required_count', 0)} recognized {label} found in your resume.",
    )


def build_pdf_report(analysis: dict) -> bytes:
    """Create a multi-section PDF report and return it as bytes."""
    buffer = BytesIO()
    filename = analysis.get("filename", "resume")
    generated = datetime.now(timezone.utc).strftime("%d %b %Y, %H:%M UTC")

    document = SimpleDocTemplate(
        buffer,
        pagesize=A4,
        leftMargin=42,
        rightMargin=42,
        topMargin=44,
        bottomMargin=54,
        title=_safe(f"Resume Analysis Report - {filename}"),
        author="AI Resume Analyzer",
        subject="Rule-based resume analysis",
    )
    styles = _the_styles()
    story = []

    # Header
    story.append(Paragraph("Resume Analysis Report", styles["title"]))
    story.append(Paragraph(
        f"{_markup(filename)} &nbsp;·&nbsp; Generated {_markup(generated)}", styles["subtitle"]
    ))
    story.append(Spacer(1, 7))
    story.append(Table(
        [[""]],
        colWidths=[PAGE_WIDTH],
        rowHeights=[1],
        style=TableStyle([
            ("LINEABOVE", (0, 0), (-1, 0), 1.2, NAVY),
            ("TOPPADDING", (0, 0), (-1, -1), 0),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 0),
        ]),
    ))
    story.append(Spacer(1, 10))

    score = analysis.get("score", {})
    job_match = analysis.get("job_match", {})
    total = int(score.get("total", 0))
    label = score.get("label", "Needs work")
    summary = score.get("summary", "")

    job_big, job_title, job_text = _job_match_summary(job_match)
    score_cell = [
        Paragraph(f'{total}<font size="12" color="#CFE0FF"> / 100</font>', styles["card_big"]),
        Paragraph(_markup(label), styles["card_title"]),
        Paragraph(_markup(summary), styles["card_text"]),
    ]
    job_cell = [
        Paragraph(_markup(job_big), styles["card_big"]),
        Paragraph(_markup(job_title), styles["card_title"]),
        Paragraph(_markup(job_text), styles["card_text"]),
    ]
    summary_table = Table(
        [[score_cell, job_cell]],
        colWidths=[PAGE_WIDTH * 0.46, PAGE_WIDTH * 0.54],
        style=TableStyle([
            ("BACKGROUND", (0, 0), (0, 0), NAVY),
            ("BACKGROUND", (1, 0), (1, 0), NAVY_LIGHT),
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ("LEFTPADDING", (0, 0), (-1, -1), 14),
            ("RIGHTPADDING", (0, 0), (-1, -1), 14),
            ("TOPPADDING", (0, 0), (-1, -1), 13),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 14),
        ]),
    )
    story.append(summary_table)

    # Score breakdown
    story.append(Paragraph("Score breakdown", styles["section"]))
    rows = [[
        Paragraph("AREA", styles["header"]),
        Paragraph("POINTS", styles["header"]),
        Paragraph("RULES AND POINTS AWARDED", styles["header"]),
    ]]
    for item in score.get("breakdown", []):
        rows.append([
            Paragraph(_markup(item["label"]), styles["cell_bold"]),
            Paragraph(f'{item["score"]} / {item["max"]}', styles["cell_bold"]),
            Paragraph(_markup(item.get("note", "")), styles["cell_small"]),
        ])
    rows.append([
        Paragraph("Total", styles["cell_bold"]),
        Paragraph(f"{total} / 100", styles["cell_bold"]),
        Paragraph("Rule-based checklist score. Not a prediction of hiring decisions.", styles["cell_small"]),
    ])
    breakdown_table = Table(rows, colWidths=[108, 54, PAGE_WIDTH - 162], repeatRows=1)
    breakdown_style = [
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#E9F0FB")),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LEFTPADDING", (0, 0), (-1, -1), 7),
        ("RIGHTPADDING", (0, 0), (-1, -1), 7),
        ("TOPPADDING", (0, 0), (-1, -1), 6),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
        ("LINEBELOW", (0, 0), (-1, -2), 0.5, LINE),
        ("BACKGROUND", (0, -1), (-1, -1), SOFT_BG),
        ("LINEABOVE", (0, -1), (-1, -1), 0.8, NAVY),
    ]
    breakdown_table.setStyle(TableStyle(breakdown_style))
    story.append(breakdown_table)

    # Job description matching
    story.append(Paragraph("Job description match", styles["section"]))
    if job_match.get("provided"):
        method = job_match.get("method", "none")
        if method == "none":
            story.append(Paragraph(_markup(job_match.get("note", "")), styles["body"]))
        else:
            kind = "key terms" if method == "keywords" else "skills"
            story.append(Paragraph(
                f'<b style="color:#1D4ED8">{job_match.get("compatibility", 0)}% compatible</b> — '
                f'{job_match.get("matched_count", 0)} of {job_match.get("required_count", 0)} recognized '
                f'{kind} in the job description appear in your resume.',
                styles["body"],
            ))
            matched_names = _list_text(job_match.get("matching_skills", []), "None")
            missing_names = _list_text(job_match.get("missing_skills", []), "None — no recognized gaps found")
            story.append(Paragraph(
                f'<b>Matched {kind}:</b> <font color="#047857">{_markup(matched_names)}</font>',
                styles["body_tight"],
            ))
            story.append(Paragraph(
                f'<b>Missing {kind}:</b> <font color="#B45309">{_markup(missing_names)}</font>',
                styles["body_tight"],
            ))
            story.append(Paragraph(_markup(job_match.get("note", "")), styles["note"]))
    else:
        story.append(Paragraph(
            "No job description was added. Paste a job description in the dashboard to see matched skills, "
            "missing skills, and a compatibility percentage.",
            styles["body"],
        ))

    # Skills
    story.append(Paragraph("Skills detected", styles["section"]))
    skills = analysis.get("skills", {})
    technical = _list_text(skills.get("technical", []), "No recognized technical skills found.")
    soft = _list_text(skills.get("soft", []), "No recognized soft skills found.")
    story.append(Paragraph(
        f'<b>Technical skills ({skills.get("technical_count", 0)}):</b> {_markup(technical)}', styles["body_tight"]
    ))
    story.append(Paragraph(
        f'<b>Soft skills ({skills.get("soft_count", 0)}):</b> {_markup(soft)}', styles["body_tight"]
    ))

    # Suggestions
    story.append(Paragraph("Improvement suggestions", styles["section"]))
    suggestions = analysis.get("suggestions", [])
    if not suggestions:
        story.append(Paragraph("No suggestions were generated.", styles["body"]))
    for index, item in enumerate(suggestions, start=1):
        color = PRIORITY_COLORS.get(item.get("priority", "Low"), BLUE).hexval().replace("0x", "#")[0:7]
        story.append(Paragraph(
            f'{index}. {_markup(item.get("title", ""))} '
            f'<font size="7.4" color="{color}"><b>{_markup(item.get("priority", "").upper())}</b></font>'
            f'<font size="7.4" color="#5B6B82"> · {_markup(item.get("category", "").upper())}</font>',
            styles["suggestion_title"],
        ))
        story.append(Paragraph(_markup(item.get("detail", "")), styles["suggestion_text"]))

    # Resume details
    story.append(Paragraph("Resume details", styles["section"]))
    education = analysis.get("education", {})
    edu_details = _list_text(education.get("details", []), "No education details detected.")
    story.append(Paragraph(f"<b>Education:</b> {_markup(edu_details)}", styles["body_tight"]))

    certifications = analysis.get("certifications", {})
    cert_entries = _list_text(certifications.get("entries", []), "No certifications detected.")
    story.append(Paragraph(f"<b>Certifications:</b> {_markup(cert_entries)}", styles["body_tight"]))

    experience = analysis.get("experience", {})
    if experience.get("entry_count", 0) > 0:
        titles = _list_text(experience.get("titles", []), "Role titles not clear.")
        exp_text = (
            f'{experience.get("entry_count", 0)} role(s); dated experience: {experience.get("duration_label", "0 months")}. '
            f'Titles: {titles}'
        )
    else:
        exp_text = "No clear experience section with roles or dates was detected."
    story.append(Paragraph(f"<b>Experience:</b> {_markup(exp_text)}", styles["body_tight"]))

    projects = analysis.get("projects", {})
    if projects.get("count", 0) > 0:
        project_entries = _list_text(projects.get("entries", []), "Projects listed.")
        project_text = (
            f'{projects.get("count", 0)} project(s) detected. '
            f'Tools named: {_list_text(projects.get("tools_mentioned", []), "none recognized")}. '
            f'Entries: {project_entries}'
        )
    else:
        project_text = "No projects section detected."
    story.append(Paragraph(f"<b>Projects:</b> {_markup(project_text)}", styles["body_tight"]))

    # Formatting checks table
    story.append(Spacer(1, 4))
    story.append(Paragraph("Formatting and readability checks", styles["subsection"]))
    check_rows = [[
        Paragraph("CHECK", styles["header"]),
        Paragraph("POINTS", styles["header"]),
        Paragraph("RESULT", styles["header"]),
        Paragraph("FEEDBACK", styles["header"]),
    ]]
    for check in analysis.get("formatting", {}).get("checks", []):
        status = check.get("status", "miss")
        color = STATUS_COLORS.get(status, MUTED).hexval().replace("0x", "#")[0:7]
        check_rows.append([
            Paragraph(_markup(check.get("label", "")), styles["cell_bold"]),
            Paragraph(f'{check.get("score", 0)} / {check.get("max", 0)}', styles["cell"]),
            Paragraph(f'<font color="{color}"><b>{STATUS_LABELS.get(status, "MISSING")}</b></font>', styles["cell"]),
            Paragraph(_markup(check.get("detail", "")), styles["cell_small"]),
        ])
    check_table = Table(check_rows, colWidths=[130, 48, 57, PAGE_WIDTH - 235], repeatRows=1)
    check_table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#E9F0FB")),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LEFTPADDING", (0, 0), (-1, -1), 6),
        ("RIGHTPADDING", (0, 0), (-1, -1), 6),
        ("TOPPADDING", (0, 0), (-1, -1), 5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
        ("LINEBELOW", (0, 0), (-1, -2), 0.5, LINE),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, SOFT_BG]),
    ]))
    story.append(check_table)

    # Disclaimer band
    story.append(Spacer(1, 10))
    disclaimer = analysis.get(
        "disclaimer",
        "This score uses fixed, rule-based checks on resume text. It is not a prediction of hiring decisions.",
    )
    story.append(Table(
        [[Paragraph(f"<b>Important:</b> {_markup(disclaimer)}", styles["cell_small"])]],
        colWidths=[PAGE_WIDTH],
        style=TableStyle([
            ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#EEF4FF")),
            ("BOX", (0, 0), (-1, -1), 0.6, colors.HexColor("#C9DBF5")),
            ("LEFTPADDING", (0, 0), (-1, -1), 10),
            ("RIGHTPADDING", (0, 0), (-1, -1), 10),
            ("TOPPADDING", (0, 0), (-1, -1), 8),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 8),
        ]),
    ))

    # Extracted text appendix
    extracted = analysis.get("extracted_text", "")
    story.append(Paragraph("Extracted resume text", styles["section"]))
    limit = 6000
    if len(extracted) > limit:
        story.append(Paragraph(
            f"The first {limit:,} characters are shown below. The full text is available in the dashboard.",
            styles["note"],
        ))
        extracted = extracted[:limit].rstrip() + "…"
    story.append(Paragraph(
        _markup(extracted).replace("\n", "<br/>"),
        styles["mono"],
    ))

    document.build(story, onFirstPage=_footer, onLaterPages=_footer)
    return buffer.getvalue()
