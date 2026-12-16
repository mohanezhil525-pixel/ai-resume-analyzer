"""Public entry point for the resume analysis engine."""

from __future__ import annotations

from .job_matcher import match_resume_to_job
from .resume_scorer import analyze_resume_text, build_suggestions
from .skill_extractor import extract_skills


def analyze_resume(raw_text: str, job_description: str = "") -> dict:
    """Run all rule-based checks on extracted resume text.

    The returned dictionary is JSON-serializable and contains the score,
    section analysis, job match, and improvement suggestions.
    """
    analysis = analyze_resume_text(raw_text)
    job_match = match_resume_to_job(
        analysis["extracted_text"],
        job_description,
        resume_skills=analysis["skills"],
    )
    analysis["job_match"] = job_match
    analysis["suggestions"] = build_suggestions(analysis, job_match)
    return analysis


__all__ = ["analyze_resume", "extract_skills"]
