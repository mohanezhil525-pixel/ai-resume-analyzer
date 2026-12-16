"""AI Resume Analyzer - Flask application."""

from __future__ import annotations

import json
import logging
import os
import re
import uuid
import zipfile
from datetime import datetime, timezone
from io import BytesIO
from pathlib import Path

from flask import Flask, jsonify, render_template, request, send_file, session
from werkzeug.exceptions import HTTPException

from analyzer import analyze_resume
from analyzer.pdf_report import build_pdf_report
from analyzer.resume_parser import ResumeParseError, extract_text
from analyzer.resume_scorer import _count_words
from database.database import (
    claim_legacy_analyses,
    delete_all_analyses,
    delete_analysis,
    get_analysis,
    init_db,
    insert_analysis,
    list_analyses,
    summarize_history,
    update_analysis_result,
)

BASE_DIR = Path(__file__).resolve().parent
UPLOAD_DIR = BASE_DIR / "uploads"
SAMPLES_DIR = BASE_DIR / "samples"

MAX_FILE_BYTES = 8 * 1024 * 1024
# Leave room for the job description and multipart form overhead.
MAX_REQUEST_BYTES = MAX_FILE_BYTES + 512 * 1024
MAX_JD_CHARS = 20_000
ALLOWED_EXTENSIONS = {"pdf", "docx"}
MIN_RESUME_CHARS = 40
MIN_RESUME_WORDS = 8

UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
init_db()

app = Flask(__name__)
app.config.update(
    MAX_CONTENT_LENGTH=MAX_REQUEST_BYTES,
    MAX_FORM_MEMORY_SIZE=1_000_000,
    JSON_SORT_KEYS=False,
    SESSION_COOKIE_HTTPONLY=True,
    SESSION_COOKIE_SAMESITE="Lax",
)
# Set SECRET_KEY on the host. The fallback only protects a random browser token.
app.secret_key = os.environ.get("SECRET_KEY") or "local-dev-secret-ai-resume-analyzer"
app.logger.setLevel(logging.INFO)


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _error(message: str, status: int):
    return jsonify({"error": message}), status


def _owner(create: bool = True) -> str:
    """Return the private token for this browser, creating it on first use."""
    token = session.get("owner")
    if not token and create:
        token = uuid.uuid4().hex
        session["owner"] = token
        try:
            claim_legacy_analyses(token)
        except Exception:
            app.logger.exception("Could not assign legacy analyses to the new browser token")
    return token or ""


def _is_api_request() -> bool:
    return request.path.startswith("/api/")


def _display_filename(filename: str) -> str:
    """Return a safe display name without changing the user's language."""
    raw = (filename or "").replace("\\", "/")
    name = raw.rsplit("/", 1)[-1]
    name = re.sub(r"[\x00-\x1f\x7f]", "", name).strip().strip(".")
    name = re.sub(r"\s+", " ", name)
    if not name:
        return "resume"
    if len(name) > 120:
        stem, dot, ext = name.rpartition(".")
        name = (stem[: 119 - len(ext)] + "…" + dot + ext) if dot else name[:120]
    return name


def _file_extension(filename: str) -> str:
    return filename.rsplit(".", 1)[-1].lower() if "." in filename else ""


def _validate_signature(path: Path, extension: str) -> str | None:
    """Check that the file is a real PDF or DOCX, not just a renamed file."""
    try:
        with path.open("rb") as file_handle:
            head = file_handle.read(4096)
    except OSError:
        return "We could not read this file. Please try uploading it again."

    if extension == "pdf":
        if b"%PDF-" not in head[:1024]:
            return "This file is not a valid PDF. Export your resume as a PDF and upload it again."
        return None

    if not head.startswith(b"PK"):
        return "This file is not a valid DOCX. Save your resume as a .docx Word document and upload it again."
    try:
        with zipfile.ZipFile(path) as archive:
            names = archive.namelist()
            if "word/document.xml" not in names:
                return "This file is not a valid DOCX. Save your resume as a .docx Word document and upload it again."
            info = archive.getinfo("word/document.xml")
            if info.file_size > 25 * 1024 * 1024:
                return "This DOCX file is too large to process. Save a simpler version and upload it again."
            if archive.testzip() is not None:
                return "This DOCX file is damaged. Save it again and upload the new copy."
    except zipfile.BadZipFile:
        return "This file is not a valid DOCX. Save your resume as a .docx Word document and upload it again."
    return None


def _remove_file(path: Path) -> None:
    try:
        path.unlink(missing_ok=True)
    except OSError:
        app.logger.warning("Could not remove uploaded file: %s", path)


def _remove_upload(stored_filename: str | None) -> None:
    if not stored_filename:
        return
    safe_name = Path(stored_filename).name
    candidate = (UPLOAD_DIR / safe_name).resolve()
    if candidate.parent == UPLOAD_DIR.resolve() and candidate.is_file():
        _remove_file(candidate)


def _validate_job_description(value) -> tuple[str | None, str | None]:
    if value is None:
        return "", None
    if not isinstance(value, str):
        return None, "Job description must be text."
    if "\x00" in value:
        return None, "Job description contains invalid characters."
    text = value.strip()
    if len(text) > MAX_JD_CHARS:
        return None, f"Job description is too long. Keep it under {MAX_JD_CHARS:,} characters."
    return text, None


def _record_analysis(row: dict) -> dict:
    """Turn a database row into the full API response object."""
    data = json.loads(row["analysis_json"])
    data["id"] = row["id"]
    data["filename"] = row["original_filename"]
    data["file_type"] = row["file_type"]
    data["created_at"] = row["created_at"]
    return data


def _history_summary(row: dict) -> dict:
    data = json.loads(row["analysis_json"])
    return {
        "id": row["id"],
        "filename": row["original_filename"],
        "file_type": row["file_type"],
        "resume_score": row["resume_score"],
        "job_match": row["job_match"],
        "created_at": row["created_at"],
        "word_count": data.get("word_count", 0),
        "skill_count": data.get("skills", {}).get("total_count", 0),
    }


# ---------------------------------------------------------------------------
# Pages
# ---------------------------------------------------------------------------


@app.route("/")
def index():
    return render_template("index.html", active_page="analyze")


@app.route("/dashboard")
def dashboard():
    return render_template("dashboard.html", active_page="dashboard")


# ---------------------------------------------------------------------------
# Analysis API
# ---------------------------------------------------------------------------


@app.post("/api/analyze")
def analyze():
    upload = request.files.get("resume")
    if upload is None or not upload.filename:
        return _error("Please choose a PDF or DOCX resume to analyze.", 400)

    extension = _file_extension(upload.filename)
    if extension not in ALLOWED_EXTENSIONS:
        return _error("Unsupported file type. Please upload a PDF or DOCX file.", 400)

    job_description, jd_error = _validate_job_description(request.form.get("job_description"))
    if jd_error:
        return _error(jd_error, 400)

    display_name = _display_filename(upload.filename)
    stored_name = f"{uuid.uuid4().hex}.{extension}"
    file_path = UPLOAD_DIR / stored_name
    analysis_id = uuid.uuid4().hex
    created_at = datetime.now(timezone.utc).isoformat(timespec="seconds")
    stored = False

    try:
        upload.save(file_path)
        stored = True
        size = file_path.stat().st_size

        if size == 0:
            _remove_file(file_path)
            return _error("This file is empty. Please upload a resume that contains text.", 400)
        if size > MAX_FILE_BYTES:
            _remove_file(file_path)
            return _error("This file is larger than 8 MB. Please upload a smaller PDF or DOCX file.", 413)

        signature_error = _validate_signature(file_path, extension)
        if signature_error:
            _remove_file(file_path)
            return _error(signature_error, 400)

        extracted = extract_text(file_path)
        if len(extracted) < MIN_RESUME_CHARS or _count_words(extracted) < MIN_RESUME_WORDS:
            _remove_file(file_path)
            return _error(
                "We could not find enough text in this resume. It may be empty or an image-only scan. "
                "Upload a PDF or DOCX file that contains selectable text.",
                422,
            )

        analysis = analyze_resume(extracted, job_description)
        analysis["id"] = analysis_id
        analysis["filename"] = display_name
        analysis["file_type"] = extension
        analysis["created_at"] = created_at
        analysis["size_bytes"] = size

        job_score = analysis["job_match"].get("compatibility") if analysis["job_match"].get("provided") else None
        insert_analysis({
            "id": analysis_id,
            "original_filename": display_name,
            "stored_filename": stored_name,
            "file_type": extension,
            "resume_score": analysis["score"]["total"],
            "job_match": job_score,
            "created_at": created_at,
            "analysis_json": json.dumps(analysis, ensure_ascii=False),
            "owner_token": _owner(),
        })
        return jsonify(analysis), 201

    except ResumeParseError as exc:
        if stored:
            _remove_file(file_path)
        return _error(str(exc), 422)
    except Exception:
        if stored:
            _remove_file(file_path)
        app.logger.exception("Unexpected error while analyzing a resume")
        return _error("Something went wrong while analyzing this resume. Please try again.", 500)


@app.get("/api/history")
def history():
    try:
        limit = int(request.args.get("limit", 50))
    except (TypeError, ValueError):
        limit = 50
    owner = _owner()
    rows = list_analyses(limit=max(1, min(limit, 100)), owner_token=owner)
    all_rows = list_analyses(limit=100, owner_token=owner) if len(rows) < 100 else rows
    return jsonify({
        "analyses": [_history_summary(row) for row in rows],
        "stats": summarize_history(all_rows),
    })


@app.get("/api/analysis/<analysis_id>")
def get_analysis_result(analysis_id: str):
    row = get_analysis(analysis_id, owner_token=_owner())
    if not row:
        return _error("Analysis not found. It may have been deleted.", 404)
    return jsonify(_record_analysis(row))


@app.post("/api/analysis/<analysis_id>/job")
def update_job_match(analysis_id: str):
    owner = _owner()
    row = get_analysis(analysis_id, owner_token=owner)
    if not row:
        return _error("Analysis not found. It may have been deleted.", 404)

    payload = request.get_json(silent=True)
    if not isinstance(payload, dict):
        return _error("Send a JSON body with a job_description field.", 400)

    job_description, jd_error = _validate_job_description(payload.get("job_description"))
    if jd_error:
        return _error(jd_error, 400)
    if not job_description:
        return _error("Paste a job description before checking the match.", 400)

    old_analysis = _record_analysis(row)
    try:
        updated = analyze_resume(old_analysis.get("extracted_text", ""), job_description)
        updated["id"] = row["id"]
        updated["filename"] = row["original_filename"]
        updated["file_type"] = row["file_type"]
        updated["created_at"] = row["created_at"]
        updated["size_bytes"] = old_analysis.get("size_bytes")

        job_score = updated["job_match"].get("compatibility") if updated["job_match"].get("provided") else None
        update_analysis_result(
            row["id"],
            json.dumps(updated, ensure_ascii=False),
            updated["score"]["total"],
            job_score,
            owner_token=owner,
        )
        return jsonify(updated)
    except Exception:
        app.logger.exception("Unexpected error while updating the job match")
        return _error("We could not update the job match. Please try again.", 500)


@app.delete("/api/analysis/<analysis_id>")
def delete_single_analysis(analysis_id: str):
    row = delete_analysis(analysis_id, owner_token=_owner())
    if not row:
        return _error("Analysis not found. It may have already been deleted.", 404)
    _remove_upload(row.get("stored_filename"))
    return jsonify({"deleted": analysis_id})


@app.delete("/api/history")
def clear_history():
    rows = delete_all_analyses(owner_token=_owner())
    for row in rows:
        _remove_upload(row.get("stored_filename"))
    return jsonify({"deleted": len(rows)})


@app.get("/report/<analysis_id>")
def view_report(analysis_id: str):
    row = get_analysis(analysis_id, owner_token=_owner())
    if not row:
        return render_template("report.html", analysis=None), 404
    analysis = _record_analysis(row)
    created = analysis.get("created_at") or ""
    try:
        stamp = datetime.fromisoformat(created)
        if stamp.tzinfo is None:
            stamp = stamp.replace(tzinfo=timezone.utc)
        analysis["created_at_display"] = stamp.astimezone(timezone.utc).strftime("%d %b %Y, %H:%M UTC")
    except (TypeError, ValueError):
        analysis["created_at_display"] = created
    return render_template("report.html", analysis=analysis)


@app.get("/api/analysis/<analysis_id>/report.pdf")
def download_report(analysis_id: str):
    row = get_analysis(analysis_id, owner_token=_owner())
    if not row:
        return _error("Analysis not found. It may have been deleted.", 404)

    try:
        analysis = _record_analysis(row)
        pdf_bytes = build_pdf_report(analysis)
        inline = request.args.get("inline") == "1"
        return send_file(
            BytesIO(pdf_bytes),
            mimetype="application/pdf",
            as_attachment=not inline,
            download_name=f"resume-analysis-{analysis_id[:8]}.pdf",
            max_age=0,
        )
    except Exception:
        app.logger.exception("Unexpected error while building the PDF report")
        return _error("We could not build the PDF report. Please try again.", 500)


@app.get("/api/sample/job-description")
def sample_job_description():
    sample_path = SAMPLES_DIR / "sample_job_description.txt"
    if not sample_path.is_file():
        return _error("The sample job description is not available.", 404)
    return jsonify({
        "text": sample_path.read_text(encoding="utf-8").strip(),
        "label": "Junior Data Analyst",
    })


@app.get("/api/health")
def health():
    return jsonify({"status": "ok"})


# ---------------------------------------------------------------------------
# Response headers and error handlers
# ---------------------------------------------------------------------------


@app.after_request
def add_response_headers(response):
    response.headers.setdefault("X-Content-Type-Options", "nosniff")
    response.headers.setdefault("X-Frame-Options", "SAMEORIGIN")
    response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
    if _is_api_request():
        response.headers["Cache-Control"] = "no-store"
    return response


@app.errorhandler(413)
def handle_too_large(_error_obj):
    return _error("The upload is too large. The resume must be 8 MB or smaller.", 413)


@app.errorhandler(404)
def handle_not_found(_error_obj):
    if _is_api_request():
        return _error("Resource not found.", 404)
    return render_template("index.html", active_page="analyze"), 404


@app.errorhandler(405)
def handle_method_not_allowed(_error_obj):
    if _is_api_request():
        return _error("Method not allowed for this endpoint.", 405)
    return "Method not allowed", 405


@app.errorhandler(Exception)
def handle_unexpected_error(error):
    if isinstance(error, HTTPException):
        if _is_api_request():
            return _error(error.description or "Request failed.", error.code or 500)
        return error
    app.logger.exception("Unhandled application error")
    if _is_api_request():
        return _error("Something went wrong on the server. Please try again.", 500)
    return "Something went wrong. Please try again.", 500


if __name__ == "__main__":
    port = int(os.environ.get("PORT", "5000"))
    debug = os.environ.get("FLASK_DEBUG", "0") == "1"
    app.run(host="127.0.0.1", port=port, debug=debug, use_reloader=debug)
