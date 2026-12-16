"""Transparent, rule-based resume parsing, scoring, and suggestions.

The score is a checklist, not a prediction of hiring outcomes. Every point is
linked to a rule in this file, and each rule's points are returned to the UI.
"""

from __future__ import annotations

import math
import re
from datetime import date

from .resume_parser import clean_resume_text
from .skill_extractor import extract_skills

# ---------------------------------------------------------------------------
# Shared regular expressions and helpers
# ---------------------------------------------------------------------------

BULLET_RE = re.compile(r"^\s*(?:[•●▪■◦‣⁃∙·➢➤✓✔]|[-–—*])\s+")
BULLET_PREFIX_RE = re.compile(r"^\s*(?:[•●▪■◦‣⁃∙·➢➤✓✔]|[-–—*])\s*")

EMAIL_RE = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")
URL_RE = re.compile(
    r"(?:(?:https?://|www\.)[^\s<>()]+|"
    r"(?:linkedin\.com|github\.com|gitlab\.com|leetcode\.com|behance\.net|kaggle\.com|medium\.com)/[^\s<>()]+)",
    re.IGNORECASE,
)
WORD_RE = re.compile(r"[^\W_][\w+#.'’/-]*", re.UNICODE)
YEAR_RE = re.compile(r"\b(?:19|20)\d{2}\b")

MONTH = (
    r"(?:jan(?:uary)?|feb(?:ruary)?|mar(?:ch)?|apr(?:il)?|may|jun(?:e)?|jul(?:y)?|"
    r"aug(?:ust)?|sep(?:t|tember)?|oct(?:ober)?|nov(?:ember)?|dec(?:ember)?)"
)
DATE_RANGE_RE = re.compile(
    rf"(?:(?P<sm>{MONTH})\b\.?\s+)?(?P<sy>(?:19|20)\d{{2}})\s*"
    rf"(?:-|–|—|to|until)\s*"
    rf"(?:(?P<em>{MONTH})\b\.?\s+)?(?P<ey>(?:19|20)\d{{2}}|present|current|now|ongoing)\b",
    re.IGNORECASE,
)

ACTION_VERB_RE = re.compile(
    r"\b(?:built|build|building|developed|develop|developing|designed|designing|created|creating|"
    r"implemented|implementing|led|leading|managed|managing|launched|launching|improved|improving|"
    r"automated|automating|analyzed|analysed|analyzing|analysing|reduced|reducing|increased|increasing|"
    r"delivered|delivering|engineered|engineering|deployed|deploying|optimized|optimised|optimizing|"
    r"optimising|collaborated|collaborating|coordinated|coordinating|mentored|mentoring|streamlined|"
    r"streamlining|achieved|achieving|wrote|writing|produced|producing|conducted|conducting|researched|"
    r"researching|integrated|integrating|migrated|migrating|maintained|maintaining|supported|supporting|"
    r"tested|testing|trained|training|organized|organised|organizing|planning|planned|spearheaded|"
    r"spearheading|drove|driving|boosted|boosting|generated|generating|resolved|resolving|configured|"
    r"configuring|architected|architecting|founded|founding|initiated|initiating|presented|presenting|"
    r"prepared|preparing|tracked|tracking|facilitated|facilitating|supervised|supervising|executed|"
    r"executing|authored|authoring|transformed|transforming|redesigned|redesigning|revamped|revamping)\b",
    re.IGNORECASE,
)

METRIC_RE = re.compile(
    r"(?:\b\d+(?:\.\d+)?\s*%"
    r"|\b\d+(?:\.\d+)?\s*(?:x|times)\b"
    r"|\b\d[\d,]*(?:\.\d+)?\+?\s+(?:users|customers|students|clients|records|rows|transactions|downloads|"
    r"requests|hours|minutes|seconds|days|weeks|months|people|members|employees|engineers|developers|"
    r"test cases|tickets|leads|accounts|projects|products|countries|stores|orders|reports|dashboards|"
    r"models|features|team members)\b"
    r"|\b(?:team of|managed|led|supervised|trained|mentored)\s+\d+\b"
    r"|\b(?:accuracy|precision|recall|f1[- ]score|latency|revenue|sales|conversion|engagement|throughput|"
    r"uptime|cost savings|turnaround)\b[^.\n]{0,20}?\b\d+(?:\.\d+)?\s*%?)",
    re.IGNORECASE,
)

ROLE_KEYWORD_RE = re.compile(
    r"\b(?:intern|internship|trainee|engineer|developer|programmer|analyst|scientist|manager|designer|"
    r"consultant|associate|executive|officer|assistant|coordinator|specialist|lead|architect|administrator|"
    r"accountant|teacher|trainer|freelancer|volunteer|researcher|marketer|writer|editor|technician|operator|"
    r"supervisor|director|founder|co-founder|strategist|recruiter|nurse|lecturer|professor|tutor|apprentice|"
    r"clerk|cashier|sales|operations|human resources|hr|finance|marketing|content|product|project)\b",
    re.IGNORECASE,
)
ORG_KEYWORD_RE = re.compile(
    r"\b(?:inc|llc|ltd|limited|pvt|private|corp|corporation|company|technologies|technology|solutions|systems|"
    r"labs|laboratory|consulting|services|group|bank|hospital|university|college|institute|foundation|ngo|"
    r"agency|studio|firm|organization|organisation)\b",
    re.IGNORECASE,
)
INSTITUTION_RE = re.compile(
    r"\b(?:university|college|institute|school|academy|polytechnic)\b", re.IGNORECASE
)
COURSEWORK_RE = re.compile(
    r"\b(?:coursework|relevant courses|core courses|thesis|capstone|minor in|specialization in|"
    r"specialisation in|honors|honours)\b",
    re.IGNORECASE,
)
PROJECT_META_RE = re.compile(
    r"^\s*(?:tech(?:nology)?\s*(?:stack|used|tools)?|tools?(?:\s+used)?|stack|role|duration|timeline|"
    r"link|links|github|demo|team|team size)\s*[:\-–—]",
    re.IGNORECASE,
)
EXPERIENCE_META_RE = re.compile(
    r"^\s*(?:tech(?:nology)?\s*(?:stack|used)?|tools?(?:\s+used)?|location|duration|timeline)\s*[:\-–—]",
    re.IGNORECASE,
)

# ---------------------------------------------------------------------------
# Section parsing
# ---------------------------------------------------------------------------

SECTION_KEYS = ["summary", "education", "experience", "projects", "skills", "certifications", "achievements", "other"]
CORE_HEADINGS = ["summary", "education", "experience", "projects", "skills", "certifications"]
HEADING_LABELS = {
    "summary": "Summary",
    "education": "Education",
    "experience": "Experience",
    "projects": "Projects",
    "skills": "Skills",
    "certifications": "Certifications",
}

SECTION_ALIASES = {
    "summary": [
        "summary", "professional summary", "career summary", "executive summary", "profile",
        "professional profile", "career profile", "career objective", "objective",
        "professional objective", "about me", "about", "personal statement",
    ],
    "education": [
        "education", "academic background", "academic qualifications", "educational qualifications",
        "education details", "academics", "qualification", "qualifications", "academic details",
        "education and training", "education and certifications", "education and certification",
    ],
    "experience": [
        "experience", "work experience", "professional experience", "employment history",
        "work history", "career history", "professional background", "internship experience",
        "internships", "internship", "employment", "relevant experience", "industry experience",
        "volunteer experience", "volunteering", "volunteer",
    ],
    "projects": [
        "projects", "academic projects", "personal projects", "key projects", "selected projects",
        "project experience", "technical projects", "major projects", "mini projects", "research projects",
    ],
    "skills": [
        "skills", "technical skills", "key skills", "core competencies", "competencies", "skill set",
        "skillset", "areas of expertise", "technical proficiencies", "technical proficiency",
        "technologies", "tools and technologies", "technical expertise", "core skills",
        "professional skills",
    ],
    "certifications": [
        "certifications", "certificates", "certification", "licenses and certifications",
        "licenses and certification", "courses and certifications", "training and certifications",
        "professional certifications", "certifications and courses", "certificates and courses",
        "licenses",
    ],
    "achievements": [
        "awards", "achievements", "honors", "honours", "accomplishments", "awards and achievements",
        "achievements and awards",
    ],
    "other": [
        "languages", "language proficiency", "languages known", "interests", "hobbies",
        "hobbies and interests", "activities", "extracurricular activities", "leadership activities",
        "publications", "references", "personal details", "declaration",
    ],
}


def _heading_key(value: str) -> str:
    value = value.lower().replace("&", " and ")
    value = re.sub(r"[^a-z0-9]+", " ", value)
    return re.sub(r"\s+", " ", value).strip()


HEADING_ALIAS_MAP: dict[str, str] = {}
for _canonical, _aliases in SECTION_ALIASES.items():
    for _alias in _aliases:
        HEADING_ALIAS_MAP[_heading_key(_alias)] = _canonical


def parse_sections(text: str) -> dict:
    """Split resume text into standard sections using heading lines."""
    sections: dict[str, list[str]] = {key: [] for key in SECTION_KEYS}
    sections["header"] = []
    found_order: list[str] = []
    current: str | None = None

    for raw_line in text.split("\n"):
        line = raw_line.strip()
        if not line:
            continue

        heading_key: str | None = None
        inline_content: str | None = None

        # Exact heading lines, with or without a trailing colon.
        exact_key = _heading_key(line[:-1] if line.endswith(":") else line)
        if exact_key in HEADING_ALIAS_MAP:
            heading_key = HEADING_ALIAS_MAP[exact_key]
        elif ":" in line:
            head, rest = line.split(":", 1)
            head_key = _heading_key(head)
            if head_key in HEADING_ALIAS_MAP and len(head.strip()) <= 42:
                heading_key = HEADING_ALIAS_MAP[head_key]
                inline_content = rest.strip()

        if heading_key:
            current = heading_key
            if heading_key not in found_order:
                found_order.append(heading_key)
            if inline_content:
                sections[heading_key].append(inline_content)
        elif current is None:
            sections["header"].append(line)
        else:
            sections[current].append(line)

    section_texts = {
        key: "\n".join(lines).strip()
        for key, lines in sections.items()
        if key != "header"
    }
    present = [key for key in found_order if section_texts.get(key)]
    return {
        "sections": section_texts,
        "lines": {key: lines for key, lines in sections.items() if key != "header"},
        "header": sections["header"],
        "present": present,
        "found_order": found_order,
    }


# ---------------------------------------------------------------------------
# Small utilities
# ---------------------------------------------------------------------------


def _shorten(value: str, limit: int = 110) -> str:
    value = re.sub(r"\s+", " ", value).strip()
    if len(value) <= limit:
        return value
    return value[: limit - 1].rstrip() + "…"


def _strip_bullet(value: str) -> str:
    return BULLET_PREFIX_RE.sub("", value).strip()


def _round_half_up(value: float) -> int:
    return int(math.floor(value + 0.5))


def _count_words(text: str) -> int:
    return len(WORD_RE.findall(text))


def _distinct_action_verbs(text: str) -> list[str]:
    seen: list[str] = []
    for match in ACTION_VERB_RE.finditer(text):
        verb = match.group(0).lower()
        if verb not in seen:
            seen.append(verb)
    return seen


def _clean_links(text: str) -> list[str]:
    links: list[str] = []
    for match in URL_RE.finditer(text):
        link = match.group(0).rstrip(".,;:)]}")
        if link and link.lower() not in [item.lower() for item in links]:
            links.append(link)
    return links


def _find_phone(text: str) -> str | None:
    candidate_re = re.compile(r"(?<!\d)(?:\+?\d[\d\s().-]{8,}\d)(?!\d)")
    for line in text.split("\n"):
        for match in candidate_re.finditer(line):
            candidate = re.sub(r"\s+", " ", match.group(0)).strip()
            digits = re.sub(r"\D", "", candidate)
            if not (10 <= len(digits) <= 15):
                continue
            separators = len(re.findall(r"[-().\s]", candidate))
            if candidate.startswith("+") or separators >= 2:
                return candidate
    return None


def _month_number(name: str | None) -> int | None:
    if not name:
        return None
    key = name.lower()[:3]
    months = {
        "jan": 1, "feb": 2, "mar": 3, "apr": 4, "may": 5, "jun": 6,
        "jul": 7, "aug": 8, "sep": 9, "oct": 10, "nov": 11, "dec": 12,
    }
    return months.get(key)


def _format_months(total: int) -> str:
    if total <= 0:
        return "0 months"
    years, months = divmod(total, 12)
    parts = []
    if years:
        parts.append(f"{years} year" + ("s" if years != 1 else ""))
    if months:
        parts.append(f"{months} month" + ("s" if months != 1 else ""))
    return " ".join(parts)


def estimate_experience_months(text: str) -> int:
    """Add up date-range durations found in the experience section (in months)."""
    total = 0
    today = date.today()
    for match in DATE_RANGE_RE.finditer(text):
        sy = int(match.group("sy"))
        sm = _month_number(match.group("sm")) or 1
        end_label = match.group("ey").lower()
        if end_label in {"present", "current", "now", "ongoing"}:
            ey, em = today.year, today.month
        else:
            ey = int(match.group("ey"))
            em = _month_number(match.group("em")) or 12
        months = (ey - sy) * 12 + (em - sm) + 1
        if 1 <= months <= 600:
            total += months
    return total


# ---------------------------------------------------------------------------
# Education
# ---------------------------------------------------------------------------

DEGREE_PATTERNS = [
    ("B.Tech", ["b.tech", "btech", "b. tech", "bachelor of technology"]),
    ("M.Tech", ["m.tech", "mtech", "m. tech", "master of technology"]),
    ("B.E.", ["b.e.", "b.e", "bachelor of engineering"]),
    ("M.E.", ["m.e.", "m.e", "master of engineering"]),
    ("BCA", ["bca", "bachelor of computer applications", "bachelor of computer application"]),
    ("MCA", ["mca", "master of computer applications", "master of computer application"]),
    ("BBA", ["bba", "bachelor of business administration"]),
    ("MBA", ["mba", "master of business administration"]),
    ("B.Com", ["b.com", "bcom", "b.com.", "bachelor of commerce"]),
    ("M.Com", ["m.com", "mcom", "m.com.", "master of commerce"]),
    ("B.Sc", ["b.sc", "b.sc.", "bsc", "bachelor of science"]),
    ("M.Sc", ["m.sc", "m.sc.", "msc", "master of science"]),
    ("B.A.", ["b.a.", "b.a", "bachelor of arts"]),
    ("M.A.", ["m.a.", "m.a", "master of arts"]),
    ("B.Arch", ["b.arch", "bachelor of architecture"]),
    ("B.Ed", ["b.ed", "bachelor of education"]),
    ("LLB", ["llb", "bachelor of laws"]),
    ("MBBS", ["mbbs", "bachelor of medicine"]),
    ("PhD", ["ph.d", "ph.d.", "phd", "doctorate", "doctoral degree", "doctor of philosophy"]),
    ("Diploma", ["diploma", "polytechnic diploma", "advanced diploma"]),
    ("Associate degree", ["associate degree", "associate's degree", "associates degree", "associate of science", "associate of arts"]),
    ("High School Diploma", ["high school diploma", "high school", "higher secondary", "senior secondary", "12th grade", "class 12", "hsc"]),
    ("Bachelor's degree", [
        "bachelor", "bachelor's", "bachelors", "bachelor of", "bachelor of science", "bachelor of arts",
        "bachelor of commerce", "bachelor of business",
    ]),
    ("Master's degree", ["master", "master's", "masters", "master of", "master of science", "master of arts"]),
]


def _degree_lookup() -> list[tuple[str, re.Pattern]]:
    entries: list[tuple[str, str]] = []
    for display, aliases in DEGREE_PATTERNS:
        for alias in aliases:
            entries.append((alias.lower(), display))
    # Longest alias first, so "bachelor of technology" wins over "bachelor".
    entries.sort(key=lambda item: (-len(item[0]), item[0]))
    compiled: list[tuple[str, re.Pattern]] = []
    for alias, display in entries:
        escaped = re.escape(alias).replace(r"\ ", r"[\s\-]+")
        compiled.append((display, re.compile(rf"(?<![a-z0-9]){escaped}(?![a-z0-9])")))
    return compiled


DEGREE_LOOKUP = _degree_lookup()

FIELD_NAMES = [
    "Computer Science", "Information Technology", "Software Engineering", "Data Science",
    "Artificial Intelligence", "Machine Learning", "Electrical Engineering",
    "Electronics and Communication", "Electronics Engineering", "Electronics",
    "Mechanical Engineering", "Civil Engineering", "Chemical Engineering",
    "Business Administration", "Commerce", "Accounting", "Finance", "Economics", "Statistics",
    "Mathematics", "Physics", "Chemistry", "Biotechnology", "Architecture", "Design", "Law",
    "Medicine", "Nursing", "Pharmacy", "Psychology", "English", "History", "Journalism",
    "Mass Communication", "Marketing", "Human Resources", "Operations",
]


def _extract_degree_names(text: str) -> list[str]:
    lowered = text.lower().replace("\u2019", "'")
    occupied: list[tuple[int, int]] = []
    found: dict[str, int] = {}
    for display, pattern in DEGREE_LOOKUP:
        for match in pattern.finditer(lowered):
            start, end = match.span()
            if start == end or any(start < used_end and end > used_start for used_start, used_end in occupied):
                continue
            occupied.append((start, end))
            found.setdefault(display, start)
    return [name for name, _ in sorted(found.items(), key=lambda item: item[1])]


def _extract_fields(text: str) -> list[str]:
    """Find fields of study, preferring lines that name a degree."""
    degree_lines = [line for line in text.split("\n") if _extract_degree_names(line)]
    scope = "\n".join(degree_lines) if degree_lines else text
    lowered = scope.lower()
    selected: list[tuple[int, int, str]] = []
    for field in sorted(FIELD_NAMES, key=len, reverse=True):
        match = re.search(rf"(?<![a-z]){re.escape(field.lower())}(?![a-z])", lowered)
        if not match:
            continue
        start, end = match.span()
        if any(start < used_end and end > used_start for used_start, used_end, _ in selected):
            continue
        selected.append((start, end, field))
    return [field for _, _, field in sorted(selected, key=lambda item: item[0])[:2]]


def _extract_performance(text: str) -> list[str]:
    results: list[str] = []
    cgpa_match = re.search(
        r"\b(?:cgpa|gpa)\s*(?:[:=\-]|is|of)?\s*(\d+(?:\.\d+)?)(?:\s*/\s*(\d+(?:\.\d+)?))?",
        text, re.IGNORECASE,
    )
    if cgpa_match:
        value, scale = cgpa_match.group(1), cgpa_match.group(2)
        results.append(f"CGPA {value}/{scale}" if scale else f"CGPA {value}")
    else:
        scale_match = re.search(r"\b(\d+(?:\.\d+)?)\s*/\s*10(?:\.0)?\b", text)
        if scale_match:
            results.append(f"CGPA {scale_match.group(1)}/10")

    percent_match = re.search(r"\b(\d{1,3}(?:\.\d+)?)\s*%", text)
    if percent_match:
        results.append(f"{percent_match.group(1)}%")
    else:
        percent_match = re.search(
            r"\b(?:percentage|marks|score)\s*(?:[:=\-]|is|of)?\s*(\d{1,3}(?:\.\d+)?)",
            text, re.IGNORECASE,
        )
        if percent_match:
            results.append(f"{percent_match.group(1)}%")

    class_match = re.search(
        r"\b(first class with distinction|first class|distinction|second class|honours|honors)\b",
        text, re.IGNORECASE,
    )
    if class_match:
        results.append(class_match.group(1).title())

    # Keep up to two different result strings, without duplicates.
    unique: list[str] = []
    for item in results:
        if item not in unique:
            unique.append(item)
    return unique[:2]


def _find_institution_line(lines: list[str]) -> str | None:
    for line in lines:
        cleaned = _strip_bullet(line)
        if INSTITUTION_RE.search(cleaned) and len(cleaned) >= 5:
            return _shorten(cleaned, 115)
    return None


def _analyze_education(full_text: str, edu_text: str) -> dict:
    edu_lines = edu_text.split("\n") if edu_text else []
    full_lines = full_text.split("\n")
    degrees = _extract_degree_names(full_text)
    fields = _extract_fields(edu_text) if edu_text else []
    performance = _extract_performance(edu_text) if edu_text else []
    institution_line = _find_institution_line(edu_lines) or _find_institution_line(full_lines)
    institution_found = institution_line is not None
    years = YEAR_RE.findall(edu_text) if edu_text else []
    graduation_year = max(years) if years else None
    has_coursework = bool(COURSEWORK_RE.search(edu_text)) if edu_text else False

    degree_points = 8 if degrees else 0
    field_or_result_points = 4 if (fields or performance) else 0
    institution_points = 2 if institution_found else 0
    year_or_coursework_points = 1 if (graduation_year or has_coursework) else 0

    criteria = [
        {"label": "Degree", "score": degree_points, "max": 8},
        {"label": "Field or academic result", "score": field_or_result_points, "max": 4},
        {"label": "Institution", "score": institution_points, "max": 2},
        {"label": "Year or coursework", "score": year_or_coursework_points, "max": 1},
    ]

    details: list[str] = []
    for value in degrees + fields + performance:
        if value not in details:
            details.append(value)
    if institution_line and institution_line not in details:
        details.append(institution_line)
    if graduation_year and has_coursework:
        details.append(f"Coursework / honours listed")
    elif graduation_year:
        details.append(f"Class of {graduation_year}")
    elif has_coursework:
        details.append("Relevant coursework listed")

    return {
        "present": bool(edu_text) or bool(degrees),
        "degrees": degrees,
        "fields": fields,
        "performance": performance,
        "institution": institution_line,
        "has_institution": institution_found,
        "graduation_year": graduation_year,
        "has_coursework": has_coursework,
        "criteria": criteria,
        "score": sum(item["score"] for item in criteria),
        "details": details[:6],
    }


# ---------------------------------------------------------------------------
# Experience
# ---------------------------------------------------------------------------


def _analyze_experience(exp_text: str) -> dict:
    lines = exp_text.split("\n") if exp_text else []
    present = bool(exp_text)

    date_lines: list[str] = []
    title_candidates: list[str] = []
    for raw_line in lines:
        line = raw_line.strip()
        if not line:
            continue
        is_bullet = bool(BULLET_RE.match(line))
        cleaned = _strip_bullet(line)
        if DATE_RANGE_RE.search(cleaned):
            date_lines.append(cleaned)
        if is_bullet or len(cleaned) > 150 or EXPERIENCE_META_RE.match(cleaned):
            continue
        if ACTION_VERB_RE.match(cleaned):
            continue
        if not cleaned[0].isupper() and not cleaned[0].isdigit():
            continue
        if cleaned.endswith((".", "!", "?", ";", ",")):
            continue
        if DATE_RANGE_RE.search(cleaned) or ROLE_KEYWORD_RE.search(cleaned) or ORG_KEYWORD_RE.search(cleaned):
            title_candidates.append(_shorten(cleaned, 115))

    date_count = len(date_lines)
    role_lines = [item for item in title_candidates if ROLE_KEYWORD_RE.search(item)]
    has_dates = date_count > 0
    has_role_evidence = bool(ROLE_KEYWORD_RE.search(exp_text)) if present else False
    has_org_evidence = bool(ORG_KEYWORD_RE.search(exp_text)) if present else False
    relevant_evidence = bool(present and (has_dates or has_role_evidence or has_org_evidence))

    if relevant_evidence:
        entry_count = date_count if date_count else max(1, len(role_lines))
    else:
        entry_count = 0

    duration_months = estimate_experience_months(exp_text) if present else 0
    action_verbs = _distinct_action_verbs(exp_text) if present else []
    action_count = len(action_verbs)
    has_metrics = bool(METRIC_RE.search(exp_text)) if present else False

    # Lead with actual role titles when they can be identified.
    titles: list[str] = []
    for item in role_lines + title_candidates:
        if item not in titles:
            titles.append(item)
    titles = titles[:4]

    relevant_points = 10 if relevant_evidence else 0
    if not relevant_evidence:
        duration_points = 0
    elif duration_months >= 12 or entry_count >= 2:
        duration_points = 4
    elif duration_months > 0 or entry_count >= 1:
        duration_points = 2
    else:
        duration_points = 0

    if action_count >= 2:
        action_points = 3
    elif action_count == 1:
        action_points = 1
    else:
        action_points = 0
    metrics_points = 3 if has_metrics else 0

    criteria = [
        {"label": "Relevant experience", "score": relevant_points, "max": 10},
        {"label": "Duration or multiple roles", "score": duration_points, "max": 4},
        {"label": "Action verbs", "score": action_points, "max": 3},
        {"label": "Measurable results", "score": metrics_points, "max": 3},
    ]

    return {
        "present": present,
        "relevant": relevant_evidence,
        "entry_count": entry_count,
        "titles": titles,
        "duration_months": duration_months,
        "duration_label": _format_months(duration_months),
        "has_dates": has_dates,
        "action_verbs": action_verbs[:12],
        "action_count": action_count,
        "has_metrics": has_metrics,
        "criteria": criteria,
        "score": sum(item["score"] for item in criteria),
    }


# ---------------------------------------------------------------------------
# Projects
# ---------------------------------------------------------------------------


def _analyze_projects(proj_text: str, all_links: list[str]) -> dict:
    lines = proj_text.split("\n") if proj_text else []
    present = bool(proj_text)

    entry_candidates: list[str] = []
    action_verbs = _distinct_action_verbs(proj_text) if present else []
    for raw_line in lines:
        line = raw_line.strip()
        if not line:
            continue
        cleaned = _strip_bullet(line)
        if BULLET_RE.match(line):
            continue
        if PROJECT_META_RE.match(cleaned):
            continue
        if ACTION_VERB_RE.match(cleaned):
            continue
        if len(cleaned) < 3 or len(cleaned) > 140:
            continue
        # Lines that start in lowercase or end like a sentence are usually
        # wrapped descriptions from the PDF, not project titles.
        if not cleaned[0].isupper() and not cleaned[0].isdigit():
            continue
        if cleaned.endswith((".", "!", "?", ";", ",")):
            continue
        entry_candidates.append(_shorten(cleaned, 115))

    entries: list[str] = []
    for item in entry_candidates:
        if item not in entries:
            entries.append(item)

    if present and not entries:
        # Content exists (for example, only bullet descriptions). Count one project.
        first_content = next((_strip_bullet(line) for line in lines if line.strip()), "")
        if first_content:
            entries = [_shorten(first_content, 115)]

    count = len(entries) if present else 0
    metrics = bool(METRIC_RE.search(proj_text)) if present else False
    has_action = bool(action_verbs)
    tools = extract_skills(proj_text)["technical"] if present else []
    tool_names = [item["name"] for item in tools]
    project_links = _clean_links(proj_text) if present else []
    profile_links = [link for link in all_links if any(host in link.lower() for host in ("github.com", "gitlab.com", "leetcode.com"))]
    has_link = bool(project_links or profile_links)

    if count >= 3:
        depth_points = 10
    elif count == 2:
        depth_points = 8
    elif count == 1:
        depth_points = 5
    else:
        depth_points = 0

    if metrics and has_action:
        result_action_points = 5
    elif metrics or has_action:
        result_action_points = 3
    else:
        result_action_points = 0

    tools_points = 3 if tool_names else 0
    link_points = 2 if has_link else 0

    criteria = [
        {"label": "Project depth", "score": depth_points, "max": 10},
        {"label": "Results and action verbs", "score": result_action_points, "max": 5},
        {"label": "Tools named", "score": tools_points, "max": 3},
        {"label": "Code or demo link", "score": link_points, "max": 2},
    ]

    return {
        "present": present,
        "count": count,
        "entries": entries[:6],
        "has_metrics": metrics,
        "has_action_verbs": has_action,
        "action_verbs": action_verbs[:10],
        "tools_mentioned": tool_names[:12],
        "has_link": has_link,
        "has_project_link": bool(project_links),
        "criteria": criteria,
        "score": sum(item["score"] for item in criteria),
    }


# ---------------------------------------------------------------------------
# Certifications
# ---------------------------------------------------------------------------

CERT_FALLBACK_RE = re.compile(
    r"\b(?:coursera|udemy|nptel|edx|pluralsight|linkedin learning|scrum master|pmp|aws certified|"
    r"microsoft certified|google cloud certified|azure certified|six sigma|comptia)\b",
    re.IGNORECASE,
)


def _analyze_certifications(text: str, cert_text: str, header_lines: list[str]) -> dict:
    entries: list[str] = []
    if cert_text:
        for raw_line in cert_text.split("\n"):
            cleaned = _strip_bullet(raw_line)
            if len(cleaned) < 2:
                continue
            pieces = [part.strip() for part in re.split(r"\s*;\s*", cleaned) if part.strip()]
            if len(pieces) == 1 and len(cleaned) > 130:
                pieces = [cleaned]
            for piece in pieces:
                short = _shorten(piece, 130)
                if short not in entries:
                    entries.append(short)
    else:
        # No certifications heading: look for clear credential or issuer names.
        for line in text.split("\n"):
            cleaned = _strip_bullet(line)
            if len(cleaned) < 4 or len(cleaned) > 140:
                continue
            if _heading_key(cleaned.rstrip(":")) in HEADING_ALIAS_MAP:
                continue
            if CERT_FALLBACK_RE.search(cleaned) and cleaned not in entries:
                entries.append(_shorten(cleaned, 130))

    return {
        "present": bool(entries),
        "entries": entries[:8],
        "count": len(entries),
    }


# ---------------------------------------------------------------------------
# Formatting and readability
# ---------------------------------------------------------------------------


def _formatting_status(earned: int, maximum: int) -> str:
    if earned >= maximum:
        return "pass"
    if earned > 0:
        return "partial"
    return "miss"


def _analyze_formatting(text: str, present: list[str]) -> dict:
    email_match = EMAIL_RE.search(text)
    email = email_match.group(0) if email_match else None
    phone = _find_phone(text)
    links = _clean_links(text)
    has_profile_link = bool(links)
    words = _count_words(text)
    bullet_count = sum(1 for line in text.split("\n") if BULLET_RE.match(line))
    has_dates = bool(DATE_RANGE_RE.search(text))

    headings = [key for key in CORE_HEADINGS if key in present]
    heading_count = len(headings)
    heading_labels = [HEADING_LABELS[key] for key in headings]
    missing_headings = [HEADING_LABELS[key] for key in CORE_HEADINGS if key not in present]
    heading_points = min(heading_count, 5)

    if 250 <= words <= 900:
        length_points = 4
    elif 150 <= words < 250 or 900 < words <= 1100:
        length_points = 2
    else:
        length_points = 0

    if bullet_count >= 5:
        bullet_points = 3
    elif bullet_count >= 3:
        bullet_points = 2
    elif bullet_count >= 1:
        bullet_points = 1
    else:
        bullet_points = 0

    date_points = 2 if has_dates else 0
    email_points = 2 if email else 0
    phone_points = 2 if phone else 0
    link_points = 2 if has_profile_link else 0

    missing_contacts = []
    if not email:
        missing_contacts.append("email address")
    if not phone:
        missing_contacts.append("phone number")

    checks = [
        {
            "key": "email", "label": "Email address", "score": email_points, "max": 2,
            "status": _formatting_status(email_points, 2),
            "detail": email or "Add a professional email address at the top.",
        },
        {
            "key": "phone", "label": "Phone number", "score": phone_points, "max": 2,
            "status": _formatting_status(phone_points, 2),
            "detail": phone or "Add a phone number with the country code.",
        },
        {
            "key": "link", "label": "Profile link", "score": link_points, "max": 2,
            "status": _formatting_status(link_points, 2),
            "detail": links[0] if links else "Add a LinkedIn, GitHub, or portfolio link.",
        },
        {
            "key": "headings", "label": "Clear section headings", "score": heading_points, "max": 5,
            "status": _formatting_status(heading_points, 5),
            "detail": (
                "Found: " + ", ".join(heading_labels)
                if heading_labels
                else "Use standard headings such as Summary, Skills, Education, Projects, and Experience."
            ),
        },
        {
            "key": "length", "label": "Resume length", "score": length_points, "max": 4,
            "status": _formatting_status(length_points, 4),
            "detail": f"{words} words. Full marks for 250–900 words; partial for 150–249 or 901–1100.",
        },
        {
            "key": "bullets", "label": "Bullet points", "score": bullet_points, "max": 3,
            "status": _formatting_status(bullet_points, 3),
            "detail": f"{bullet_count} bullet point" + ("" if bullet_count == 1 else "s") + " found. Full marks at 5+.",
        },
        {
            "key": "dates", "label": "Date ranges", "score": date_points, "max": 2,
            "status": _formatting_status(date_points, 2),
            "detail": "Date ranges found." if has_dates else "Add date ranges such as Jan 2024 – Present.",
        },
    ]

    return {
        "email": email,
        "phone": phone,
        "links": links,
        "has_profile_link": has_profile_link,
        "word_count": words,
        "bullet_count": bullet_count,
        "has_dates": has_dates,
        "headings": heading_labels,
        "heading_count": heading_count,
        "missing_headings": missing_headings,
        "missing_contacts": missing_contacts,
        "checks": checks,
        "score": sum(check["score"] for check in checks),
    }


# ---------------------------------------------------------------------------
# Main scoring
# ---------------------------------------------------------------------------


def _grade(total: int) -> tuple[str, str]:
    if total >= 85:
        return "Excellent", "A strong, well-structured resume with most key sections in place."
    if total >= 70:
        return "Strong", "A solid resume. A few targeted fixes can make it stronger."
    if total >= 55:
        return "Developing", "The basics are there. Focus on the gaps below."
    return "Needs work", "Several key sections or details are missing. Start with the high-priority fixes."


def _criteria_note(criteria: list[dict]) -> str:
    return " · ".join(f"{item['label']} {item['score']}/{item['max']}" for item in criteria)


def analyze_resume_text(raw_text: str) -> dict:
    """Analyze resume text without a job description."""
    text = clean_resume_text(raw_text)
    parsed = parse_sections(text)
    sections = parsed["sections"]
    present = parsed["present"]

    skills = extract_skills(text)
    formatting = _analyze_formatting(text, present)
    education = _analyze_education(text, sections.get("education", ""))
    experience = _analyze_experience(sections.get("experience", ""))
    projects = _analyze_projects(sections.get("projects", ""), formatting["links"])
    certifications = _analyze_certifications(text, sections.get("certifications", ""), parsed["header"])

    # Skills: 18 points for technical skills (full at 10+), 7 for soft skills (full at 4+).
    tech_points = _round_half_up(min(skills["technical_count"], 10) / 10 * 18)
    soft_points = _round_half_up(min(skills["soft_count"], 4) / 4 * 7)
    skills_criteria = [
        {"label": "Technical skills", "score": tech_points, "max": 18},
        {"label": "Soft skills", "score": soft_points, "max": 7},
    ]

    breakdown = [
        {
            "key": "skills",
            "label": "Skills",
            "score": tech_points + soft_points,
            "max": 25,
            "criteria": skills_criteria,
            "note": _criteria_note(skills_criteria),
        },
        {
            "key": "education",
            "label": "Education",
            "score": education["score"],
            "max": 15,
            "criteria": education["criteria"],
            "note": _criteria_note(education["criteria"]),
        },
        {
            "key": "projects",
            "label": "Projects",
            "score": projects["score"],
            "max": 20,
            "criteria": projects["criteria"],
            "note": _criteria_note(projects["criteria"]),
        },
        {
            "key": "experience",
            "label": "Experience",
            "score": experience["score"],
            "max": 20,
            "criteria": experience["criteria"],
            "note": _criteria_note(experience["criteria"]),
        },
        {
            "key": "formatting",
            "label": "Formatting & readability",
            "score": formatting["score"],
            "max": 20,
            "criteria": [
                {"label": check["label"], "score": check["score"], "max": check["max"]}
                for check in formatting["checks"]
            ],
            "note": " · ".join(f"{c['label']} {c['score']}/{c['max']}" for c in formatting["checks"]),
        },
    ]

    total = sum(item["score"] for item in breakdown)
    label, summary = _grade(total)

    return {
        "extracted_text": text,
        "word_count": formatting["word_count"],
        "character_count": len(text),
        "skills": skills,
        "score": {
            "total": total,
            "max": 100,
            "label": label,
            "summary": summary,
            "breakdown": breakdown,
        },
        "education": education,
        "experience": experience,
        "projects": projects,
        "certifications": certifications,
        "formatting": formatting,
        "sections_found": [HEADING_LABELS[key] for key in CORE_HEADINGS if key in present],
        "disclaimer": (
            "This score uses fixed, rule-based checks on the text of your resume. "
            "It is feedback to help you improve your resume, not a prediction of hiring decisions."
        ),
    }


# ---------------------------------------------------------------------------
# Improvement suggestions
# ---------------------------------------------------------------------------


def _suggestion(priority: str, category: str, title: str, detail: str) -> dict:
    return {"priority": priority, "category": category, "title": title, "detail": detail}


def build_suggestions(analysis: dict, job_match: dict) -> list[dict]:
    """Build prioritized, specific suggestions from the rule results."""
    suggestions: list[dict] = []
    skills = analysis["skills"]
    edu = analysis["education"]
    proj = analysis["projects"]
    exp = analysis["experience"]
    fmt = analysis["formatting"]
    certs = analysis["certifications"]
    criteria = {item["key"]: item for item in analysis["score"]["breakdown"]}

    def crit(key: str, label: str) -> int:
        for item in criteria[key]["criteria"]:
            if item["label"] == label:
                return item["score"]
        return 0

    missing = job_match.get("missing_skills", []) if job_match.get("provided") else []
    missing_names = [item["name"] for item in missing]
    method = job_match.get("method", "none")
    if missing_names:
        names = ", ".join(missing_names[:6]) + ("…" if len(missing_names) > 6 else "")
        if method == "keywords":
            suggestions.append(_suggestion(
                "High", "Job match", "Add the job's missing keywords",
                f"The job description highlights these terms that are not in your resume: {names}. "
                "Add them only where they truthfully describe your work, projects, or coursework.",
            ))
        else:
            suggestions.append(_suggestion(
                "High", "Job match", "Add the job's missing skills",
                f"The job description asks for {names}. Your resume does not show them. "
                "Add them only if you can support them with real projects, work, or coursework.",
            ))
    elif job_match.get("provided") and method == "none":
        suggestions.append(_suggestion(
            "Low", "Job match", "Paste a fuller job description",
            "We could not recognize skills or key terms in that job description. "
            "Paste the duties and requirements sections so the comparison has more to work with.",
        ))

    if skills["technical_count"] < 8:
        suggestions.append(_suggestion(
            "High" if skills["technical_count"] < 4 else "Medium",
            "Skills", "Show more relevant technical skills",
            f"Your resume shows {skills['technical_count']} recognized technical skill"
            f"{'' if skills['technical_count'] == 1 else 's'}. Add the languages, tools, and platforms you "
            "really use in a dedicated Skills section. Use exact tool names so they are easy to find.",
        ))
    if skills["soft_count"] < 3:
        suggestions.append(_suggestion(
            "Medium", "Skills", "Show soft skills with evidence",
            f"Your resume shows {skills['soft_count']} recognized soft skill"
            f"{'' if skills['soft_count'] == 1 else 's'}. Add skills such as communication, teamwork, or "
            "problem solving in your summary or bullets, and back them with a short example.",
        ))

    if not edu["degrees"]:
        suggestions.append(_suggestion(
            "High", "Education", "Add your education details",
            "Include your degree or diploma, field of study, institution, and graduation year. "
            "If you are still studying, add your expected graduation date.",
        ))
    else:
        if crit("education", "Field or academic result") < 4:
            suggestions.append(_suggestion(
                "Medium", "Education", "Add your field of study or academic result",
                "State your major or specialization, and add your CGPA, GPA, percentage, or class if it is strong.",
            ))
        if crit("education", "Institution") < 2:
            suggestions.append(_suggestion(
                "Low", "Education", "Name your institution",
                "Add the name of your university, college, or school next to your degree.",
            ))
        if crit("education", "Year or coursework") < 1:
            suggestions.append(_suggestion(
                "Low", "Education", "Add your graduation year or relevant coursework",
                "Add your graduation year. You can also list two or three courses that fit the roles you want.",
            ))

    if proj["count"] == 0:
        suggestions.append(_suggestion(
            "High", "Projects", "Add 2–3 relevant projects",
            "Describe what you built, the tools you used, and the result. Coursework, personal projects, "
            "and hackathons all count. Use a Projects heading so they are easy to find.",
        ))
    else:
        if proj["count"] == 1:
            suggestions.append(_suggestion(
                "Medium", "Projects", "Add another project to show depth",
                "One project is a good start. Add one or two more that use different skills or show a bigger result.",
            ))
        result_action = crit("projects", "Results and action verbs")
        if result_action < 5:
            if not proj["has_metrics"] and not proj["has_action_verbs"]:
                suggestions.append(_suggestion(
                    "Medium", "Projects", "Strengthen your project descriptions",
                    "Start each project bullet with an action verb such as Built, Designed, or Improved. "
                    "Then add a real result, such as users reached, time saved, or accuracy.",
                ))
            elif not proj["has_metrics"]:
                suggestions.append(_suggestion(
                    "Medium", "Projects", "Add results to your project bullets",
                    "Use real numbers where you can: users, time saved, accuracy, dataset size, or cost reduced. "
                    "Do not invent numbers; use an honest estimate if needed.",
                ))
            else:
                suggestions.append(_suggestion(
                    "Low", "Projects", "Start project bullets with action verbs",
                    "Begin each bullet with a strong verb such as Built, Automated, Designed, or Analyzed.",
                ))
        if not proj["tools_mentioned"]:
            suggestions.append(_suggestion(
                "Medium", "Projects", "Name the tools used in each project",
                "Add the languages, libraries, and platforms in each project bullet or a short 'Tech stack:' line.",
            ))
        if not proj["has_link"] and fmt["has_profile_link"]:
            suggestions.append(_suggestion(
                "Low", "Projects", "Link each project to code or a live demo",
                "Add a GitHub repository or live demo link next to your strongest projects, when one exists.",
            ))

    if not exp["present"] or exp["entry_count"] == 0:
        suggestions.append(_suggestion(
            "Medium", "Experience", "Add experience beyond coursework",
            "Include internships, part-time jobs, freelance work, volunteering, or leadership roles with dates. "
            "If you have none yet, add a project or practicum under an Experience heading only if it was real work.",
        ))
    else:
        if crit("experience", "Duration or multiple roles") < 4:
            if exp["duration_months"] > 0:
                detail = (
                    f"Your dated experience adds up to about {exp['duration_label']}. Add other internships, "
                    "freelance work, volunteering, or leadership roles with dates if you have them."
                )
            else:
                detail = (
                    "Add clear start and end dates to each role. Include other internships, freelance work, "
                    "volunteering, or leadership roles if you have them."
                )
            suggestions.append(_suggestion(
                "Low", "Experience", "Show more experience or a longer track record",
                detail,
            ))
        if not exp["has_metrics"]:
            suggestions.append(_suggestion(
                "Medium", "Experience", "Quantify your work experience",
                "Add real numbers to your bullets, such as team size, time saved, volume handled, or improvement "
                "in a metric. Numbers make your impact easier to understand.",
            ))
        if crit("experience", "Action verbs") < 3:
            suggestions.append(_suggestion(
                "Low", "Experience", "Start experience bullets with strong action verbs",
                "Use verbs such as Built, Automated, Managed, Reduced, or Delivered at the start of each bullet.",
            ))

    if not certs["present"]:
        suggestions.append(_suggestion(
            "Low", "Certifications", "Add relevant certifications",
            "List certifications you already hold, with the issuer and year. If you have none, a short course "
            "certificate in a skill from the job description can show initiative.",
        ))

    if not fmt["email"] or not fmt["phone"]:
        missing_text = " and ".join(fmt["missing_contacts"])
        suggestions.append(_suggestion(
            "High", "Formatting", "Add complete contact details",
            f"Your resume is missing a {missing_text}. Put your email and phone number at the top so a recruiter "
            "can reach you.",
        ))
    if not fmt["has_profile_link"]:
        suggestions.append(_suggestion(
            "Low", "Formatting", "Add a LinkedIn, GitHub, or portfolio link",
            "A profile link gives recruiters a place to see your work. Add a link to your strongest professional "
            "profile or project portfolio.",
        ))
    if fmt["heading_count"] < 5:
        if fmt["missing_headings"]:
            missing_heads = ", ".join(fmt["missing_headings"][:5])
            detail = (
                f"You have {fmt['heading_count']} of the 6 core headings. Add or rename headings so these are clear: "
                f"{missing_heads}. Standard headings help both people and software scan your resume."
            )
        else:
            detail = "Use standard headings such as Summary, Skills, Education, Projects, and Experience."
        suggestions.append(_suggestion(
            "Medium", "Formatting", "Use clear section headings",
            detail,
        ))
    if crit("formatting", "Resume length") < 4:
        suggestions.append(_suggestion(
            "Medium", "Formatting", "Bring your resume closer to 250–900 words",
            f"Your resume has {fmt['word_count']} words. Aim for 250–900 words: add detail about projects and "
            "results if it is short, or cut repeated duties and older coursework if it is long.",
        ))
    if crit("formatting", "Bullet points") < 3:
        suggestions.append(_suggestion(
            "Medium" if fmt["bullet_count"] == 0 else "Low",
            "Formatting", "Use bullet points to make your resume easy to scan",
            "Use 3–6 bullet points for each main role or project. Start each bullet with an action verb and keep "
            "it to one or two lines.",
        ))
    if not fmt["has_dates"]:
        suggestions.append(_suggestion(
            "Low", "Formatting", "Add date ranges to education and experience",
            "Use a consistent format, such as Jan 2024 – Present or 2021 – 2025, so your timeline is clear.",
        ))

    if not suggestions:
        suggestions.append(_suggestion(
            "Low", "Tailoring", "Keep tailoring your resume for each role",
            "Your resume covers the core checks. For each new job, compare it with the job description and bring "
            "the most relevant skills and projects closer to the top.",
        ))

    priority_rank = {"High": 0, "Medium": 1, "Low": 2}
    suggestions.sort(key=lambda item: priority_rank[item["priority"]])
    return suggestions[:9]
