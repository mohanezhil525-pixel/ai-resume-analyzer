"""Generate the sample resume PDF and DOCX used for testing.

Run from the project root:
    python scripts/generate_samples.py
"""

from __future__ import annotations

from pathlib import Path

from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.shared import Inches, Pt, RGBColor
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.platypus import HRFlowable, Paragraph, SimpleDocTemplate, Spacer

ROOT = Path(__file__).resolve().parent.parent
SAMPLES = ROOT / "samples"

NAME = "AARAV SHARMA"
ROLE_LINE = "Early-Career Data Analyst"
CONTACT = "Bengaluru, India  |  +91 98765 43210  |  aarav.sharma@example.com  |  linkedin.com/in/aarav-sharma-data"

SUMMARY = (
    "Detail-oriented data analyst with hands-on experience in Python, SQL, and Power BI. "
    "Built machine learning and dashboard projects with clear, measurable results. Strong communicator "
    "and problem solver who enjoys turning messy data into useful insights."
)

EDUCATION = [
    "Bachelor of Technology (B.Tech) in Computer Science",
    "ABC Institute of Technology, Bengaluru  |  2021 – 2025",
    "Relevant coursework: Statistics, Data Structures & Algorithms, Database Management Systems, Machine Learning",
]

SKILLS = [
    "Technical: Python, SQL, Microsoft Excel, Power BI, Pandas, NumPy, Scikit-learn, Matplotlib, Git, Data Visualization, Statistics, Machine Learning",
    "Soft: Communication, Problem Solving, Teamwork, Attention to Detail, Adaptability",
]

EXPERIENCE = [
    "Data Analytics Intern  |  TechNova Solutions, Bengaluru  |  Jan 2025 – Jun 2025",
    "• Built interactive Power BI dashboards to track weekly sales and inventory for 3 product lines.",
    "• Automated a Python data-cleaning script that reduced manual reporting time by 35%.",
    "• Analyzed customer feedback data and presented 5 recommendations to the marketing team.",
]

PROJECTS = [
    (
        "Customer Churn Prediction  |  Python, Pandas, Scikit-learn, Matplotlib",
        [
            "• Built a machine learning model on a 7,000-customer dataset and achieved 86% accuracy.",
            "• Compared logistic regression and random forest models to identify the main churn drivers.",
        ],
    ),
    (
        "Sales Performance Dashboard  |  Power BI, SQL, Microsoft Excel",
        [
            "• Designed a 3-page dashboard that cut weekly reporting time by 4 hours for the sales team.",
            "• Wrote SQL queries to combine 12 monthly sales tables into one clean reporting model.",
        ],
    ),
    (
        "Portfolio Website  |  HTML, CSS, JavaScript",
        [
            "• Created a responsive personal website to showcase dashboards and case studies.",
            "• Automated deployment with GitHub Pages and documented the project in a README.",
        ],
    ),
]

CERTIFICATIONS = [
    "• Google Data Analytics Professional Certificate — Coursera (2024)",
    "• Microsoft Certified: Power BI Data Analyst Associate (2024)",
]


def _pdf_styles() -> dict[str, ParagraphStyle]:
    return {
        "name": ParagraphStyle("Name", fontName="Helvetica-Bold", fontSize=22, leading=25, textColor=colors.HexColor("#0B2142"), alignment=1, spaceAfter=2),
        "role": ParagraphStyle("Role", fontName="Helvetica-Bold", fontSize=10.5, leading=13, textColor=colors.HexColor("#1D4ED8"), alignment=1, spaceAfter=2),
        "contact": ParagraphStyle("Contact", fontName="Helvetica", fontSize=8.6, leading=11.5, textColor=colors.HexColor("#46566D"), alignment=1, spaceAfter=4),
        "section": ParagraphStyle("Section", fontName="Helvetica-Bold", fontSize=10.2, leading=13, textColor=colors.HexColor("#0B2142"), spaceBefore=9, spaceAfter=3),
        "body": ParagraphStyle("Body", fontName="Helvetica", fontSize=9.2, leading=13.2, textColor=colors.HexColor("#16233B"), spaceAfter=1.5),
        "title": ParagraphStyle("Title", fontName="Helvetica-Bold", fontSize=9.3, leading=13, textColor=colors.HexColor("#123A6B"), spaceBefore=2, spaceAfter=1),
        "bullet": ParagraphStyle("Bullet", fontName="Helvetica", fontSize=9.2, leading=13.2, textColor=colors.HexColor("#16233B"), leftIndent=11, firstLineIndent=-11, spaceAfter=1.2),
    }


def _section(story: list, title: str, styles: dict[str, ParagraphStyle]) -> None:
    story.append(Paragraph(title.upper(), styles["section"]))
    story.append(HRFlowable(width="100%", thickness=0.8, color=colors.HexColor("#9FB6D6"), spaceBefore=1, spaceAfter=6))


def build_pdf(path: Path) -> None:
    styles = _pdf_styles()
    document = SimpleDocTemplate(
        str(path), pagesize=A4, leftMargin=46, rightMargin=46, topMargin=40, bottomMargin=40,
        title="Aarav Sharma - Sample Resume", author="AI Resume Analyzer sample",
    )
    story: list = [
        Paragraph(NAME, styles["name"]),
        Paragraph(ROLE_LINE, styles["role"]),
        Paragraph(CONTACT.replace("|", "&nbsp;|&nbsp;"), styles["contact"]),
    ]

    _section(story, "Professional Summary", styles)
    story.append(Paragraph(SUMMARY, styles["body"]))

    _section(story, "Education", styles)
    story.append(Paragraph(EDUCATION[0], styles["title"]))
    story.append(Paragraph(EDUCATION[1], styles["body"]))
    story.append(Paragraph(EDUCATION[2], styles["body"]))

    _section(story, "Technical Skills", styles)
    for line in SKILLS:
        story.append(Paragraph(line, styles["body"]))

    _section(story, "Experience", styles)
    story.append(Paragraph(EXPERIENCE[0], styles["title"]))
    for line in EXPERIENCE[1:]:
        story.append(Paragraph(line, styles["bullet"]))

    _section(story, "Projects", styles)
    for title, bullets in PROJECTS:
        story.append(Paragraph(title, styles["title"]))
        for line in bullets:
            story.append(Paragraph(line, styles["bullet"]))

    _section(story, "Certifications", styles)
    for line in CERTIFICATIONS:
        story.append(Paragraph(line, styles["bullet"]))

    document.build(story)


def build_docx(path: Path) -> None:
    document = Document()
    section = document.sections[0]
    section.top_margin = Inches(0.65)
    section.bottom_margin = Inches(0.65)
    section.left_margin = Inches(0.75)
    section.right_margin = Inches(0.75)

    normal = document.styles["Normal"]
    normal.font.name = "Calibri"
    normal.font.size = Pt(10)
    normal.paragraph_format.space_after = Pt(2)

    def paragraph(text: str, *, bold: bool = False, size: float = 10, color: str | None = None,
                  align=None, before: float = 0, after: float = 2, style: str | None = None):
        p = document.add_paragraph(style=style) if style else document.add_paragraph()
        if align is not None:
            p.alignment = align
        p.paragraph_format.space_before = Pt(before)
        p.paragraph_format.space_after = Pt(after)
        run = p.add_run(text)
        run.bold = bold
        run.font.size = Pt(size)
        if color:
            run.font.color.rgb = RGBColor.from_string(color)
        return p

    def heading(text: str):
        paragraph(text.upper(), bold=True, size=11, color="0B2142", before=10, after=3)

    paragraph(NAME, bold=True, size=20, color="0B2142", align=WD_ALIGN_PARAGRAPH.CENTER, after=1)
    paragraph(ROLE_LINE, bold=True, size=10.5, color="1D4ED8", align=WD_ALIGN_PARAGRAPH.CENTER, after=1)
    paragraph(CONTACT, size=9, color="46566D", align=WD_ALIGN_PARAGRAPH.CENTER, after=4)

    heading("Professional Summary")
    paragraph(SUMMARY)

    heading("Education")
    paragraph(EDUCATION[0], bold=True, color="123A6B", after=1)
    paragraph(EDUCATION[1], after=1)
    paragraph(EDUCATION[2])

    heading("Technical Skills")
    for line in SKILLS:
        paragraph(line)

    heading("Experience")
    paragraph(EXPERIENCE[0], bold=True, color="123A6B", after=2)
    for line in EXPERIENCE[1:]:
        text = line.removeprefix("• ")
        paragraph(text, style="List Bullet")

    heading("Projects")
    for title, bullets in PROJECTS:
        paragraph(title, bold=True, color="123A6B", before=3, after=2)
        for line in bullets:
            paragraph(line.removeprefix("• "), style="List Bullet")

    heading("Certifications")
    for line in CERTIFICATIONS:
        paragraph(line.removeprefix("• "), style="List Bullet")

    document.save(str(path))


def main() -> None:
    SAMPLES.mkdir(exist_ok=True)
    pdf_path = SAMPLES / "sample_resume.pdf"
    docx_path = SAMPLES / "sample_resume.docx"
    build_pdf(pdf_path)
    build_docx(docx_path)
    print(f"Created {pdf_path.relative_to(ROOT)}")
    print(f"Created {docx_path.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
