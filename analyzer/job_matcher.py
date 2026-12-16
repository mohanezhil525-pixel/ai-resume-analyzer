"""Compare a resume with a pasted job description.

The main method counts recognized skills from the job description that also
appear in the resume. If the job description has no recognized skills, the
matcher falls back to important keywords. Both methods are explained in the
returned note and neither predicts hiring outcomes.
"""

from __future__ import annotations

import re

from nltk.stem import PorterStemmer

from .skill_extractor import extract_skills

_STEMMER = PorterStemmer()

_STOPWORDS_RAW = """
a an the and or but if then than so such as of at by for with about against between into through during
before after above below to from up down in out on off over under again further once here there when where
why how all any both each few more most other some no nor not only own same too very can will just should
now would could may might must shall do does did doing done have has had having be been being am is are was
were this that these those it its it's we our ours you your yours they their theirs he she his her them who
whom which what while also just etc via per across within without among along around
job jobs role roles position positions candidate candidates company companies organisation organization
description responsibilities responsibility requirements requirement required preferred nice plus
experience experienced experiences skill skills ability abilities able strong excellent good great solid
knowledge understanding familiar familiarity proficiency proficient proven demonstrated hands hand working
work works worked team teams teammate teammates collaborate collaborative environment environments
looking join help helps helping support supporting ensure ensuring drive driving create creating develop
developing design designing manage managing analyze analyzing build building use using used tools tool
technology technologies technical related field fields degree degree years year plus preferred
including include includes well also new one two three day daily basis based need needs responsible
excellent written verbal communication people person successfully successful track record high level
"""  # noqa: E501

_STOPWORDS = frozenset(_STOPWORDS_RAW.split()) | frozenset(_STEMMER.stem(word) for word in _STOPWORDS_RAW.split())
_TOKEN_RE = re.compile(r"[a-z][a-z0-9+#.'-]{2,}", re.IGNORECASE)


def _keywords(text: str) -> list[tuple[str, str, int, int]]:
    """Return (term, stem, count, first_index) for useful terms, in text order."""
    seen: dict[str, dict] = {}
    for index, match in enumerate(_TOKEN_RE.finditer(text.lower())):
        term = match.group(0).strip(".-'")
        if len(term) < 3 or term.isdigit():
            continue
        if term in _STOPWORDS:
            continue
        stem = _STEMMER.stem(term)
        if stem in _STOPWORDS or len(stem) < 3:
            continue
        if stem not in seen:
            seen[stem] = {"term": term, "stem": stem, "count": 0, "first": index}
        seen[stem]["count"] += 1
    return [(item["term"], item["stem"], item["count"], item["first"]) for item in seen.values()]


def _resume_stems(text: str) -> set[str]:
    stems = set()
    for match in _TOKEN_RE.finditer(text.lower()):
        term = match.group(0).strip(".-'")
        if len(term) >= 3 and not term.isdigit():
            stems.add(_STEMMER.stem(term))
    return stems


def _skill_entries(skills: dict) -> list[dict]:
    entries: list[dict] = []
    for item in skills.get("technical", []):
        entries.append({"name": item["name"], "kind": "technical", "category": item.get("category", "Technical")})
    for item in skills.get("soft", []):
        entries.append({"name": item["name"], "kind": "soft", "category": "Soft Skills"})
    return entries


def match_resume_to_job(resume_text: str, job_description: str = "", resume_skills: dict | None = None) -> dict:
    """Compare the resume text with a job description using rule-based checks."""
    jd = (job_description or "").strip()
    if not jd:
        return {
            "provided": False,
            "compatibility": None,
            "matched_count": 0,
            "required_count": 0,
            "matching_skills": [],
            "missing_skills": [],
            "method": "none",
            "label": "skills",
            "note": "Add a job description to compare your resume with a specific role.",
            "job_description": "",
        }

    resume_skill_data = resume_skills if resume_skills is not None else extract_skills(resume_text or "")
    resume_entries = _skill_entries(resume_skill_data)
    resume_names = {item["name"] for item in resume_entries}

    jd_entries = _skill_entries(extract_skills(jd))

    if jd_entries:
        matching = [item for item in jd_entries if item["name"] in resume_names]
        missing = [item for item in jd_entries if item["name"] not in resume_names]
        required_count = len(jd_entries)
        compatibility = int(round(len(matching) / required_count * 100 + 1e-9)) if required_count else 0
        return {
            "provided": True,
            "compatibility": compatibility,
            "matched_count": len(matching),
            "required_count": required_count,
            "matching_skills": matching,
            "missing_skills": missing,
            "method": "skills",
            "label": "skills",
            "note": (
                "Compatibility is the share of recognized skills in the job description that also appear "
                "in your resume. It is a keyword check, not a hiring prediction."
            ),
            "job_description": jd,
        }

    # Fallback: no dictionary skills were found in the job description, so use key terms.
    jd_terms = _keywords(jd)
    jd_terms.sort(key=lambda item: (-item[2], item[3]))
    jd_terms = jd_terms[:12]
    resume_stems = _resume_stems(resume_text or "")

    matching_terms = []
    missing_terms = []
    for term, stem, _count, _first in jd_terms:
        item = {"name": term, "kind": "keyword", "category": "Key term"}
        if stem in resume_stems:
            matching_terms.append(item)
        else:
            missing_terms.append(item)

    required_count = len(jd_terms)
    if required_count == 0:
        return {
            "provided": True,
            "compatibility": 0,
            "matched_count": 0,
            "required_count": 0,
            "matching_skills": [],
            "missing_skills": [],
            "method": "none",
            "label": "skills",
            "note": (
                "We could not find recognizable skills or key terms in this job description. "
                "Add more detail from the duties and requirements sections and try again."
            ),
            "job_description": jd,
        }

    compatibility = int(round(len(matching_terms) / required_count * 100 + 1e-9))
    return {
        "provided": True,
        "compatibility": compatibility,
        "matched_count": len(matching_terms),
        "required_count": required_count,
        "matching_skills": matching_terms,
        "missing_skills": missing_terms,
        "method": "keywords",
        "label": "key terms",
        "note": (
            "No dictionary skills were found in the job description, so compatibility uses important "
            "keywords instead. It is a keyword check, not a hiring prediction."
        ),
        "job_description": jd,
    }
