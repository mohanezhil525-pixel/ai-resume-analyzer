# AI Resume Analyzer

🌍 **[View Live Project Here](https://ai-resume-analyzer-vtdd.onrender.com)** 🌍

A high-performance resume review web app built for speed and clarity. Upload a PDF or DOCX resume, get a score out of 100, match it against a job description, and download a full report in seconds.

---

## Overview

This project is a rule-based resume analysis platform built with Python, Flask, and SQLite.

The platform replaces guesswork with a transparent checklist. It reads the resume text, extracts skills, checks education, projects, experience, and formatting, and shows exactly where every point came from. Job description matching highlights the skills that are missing so the user knows what to add next. Each analysis is saved in a private per-browser history, and every result can be viewed, printed, or downloaded as a PDF report.

The score is a transparent checklist. It does **not** predict hiring decisions.

---

## Features

### Scoring & Analysis
* 100-point score: Skills 25, Education 15, Projects 20, Experience 20, Formatting 20
* Rule-based skill extraction from a fixed dictionary of technical and soft skills
* Job description matching with matched skills, missing skills, and a compatibility percentage
* Prioritised improvement suggestions based on the weakest areas

### Dashboard & Reports
* Interactive dashboard with score ring, progress bars, skill chips, and formatting checks
* Printable HTML report page with Print / Save as PDF
* Downloadable PDF report generated with ReportLab
* Private history per browser for multiple resumes, with delete and clear-all controls
* Pandas summary of saved history: count, average score, best score, average job match

### Input Handling
* Drag-and-drop upload for PDF and DOCX resumes up to 8 MB
* Text extraction with PyPDF2 and python-docx, plus a preview of the extracted text
* Clear error messages for unsupported, empty, damaged, password-protected, or image-only files
* File signature checks so a renamed file cannot pass as a PDF or DOCX

---

## Technology Stack

### Backend
* Python 3.12
* Flask
* Gunicorn
* PyPDF2 and python-docx
* NLTK (Porter stemmer)
* Pandas
* ReportLab
* SQLite

### Frontend
* HTML5
* CSS3 (responsive, dark-blue and white theme)
* Vanilla JavaScript
* SVG icons and favicon

### Deployment & Tools
* Render (free web service)
* Git & GitHub

---

## Project Structure

```text
ai-resume-analyzer/
├── app.py                     # Flask routes and API
├── requirements.txt
├── render.yaml                # Render Blueprint
├── Procfile
├── .python-version
├── README.md
├── analyzer/
│   ├── __init__.py
│   ├── resume_parser.py       # PDF/DOCX text extraction
│   ├── skill_extractor.py     # Skill dictionary and matcher
│   ├── resume_scorer.py       # Scoring rules and suggestions
│   ├── job_matcher.py         # Job description comparison
│   └── pdf_report.py          # PDF report builder
├── database/
│   ├── __init__.py
│   └── database.py            # SQLite storage and Pandas summary
├── templates/
│   ├── index.html             # Upload page
│   ├── dashboard.html         # Results, history, and report download
│   └── report.html            # Printable report page
├── static/
│   ├── style.css
│   ├── script.js
│   └── favicon.svg
├── samples/
│   ├── sample_resume.pdf
│   ├── sample_resume.docx
│   └── sample_job_description.txt
├── scripts/
│   └── generate_samples.py    # Rebuilds the sample resumes
└── uploads/                   # Uploaded files (ignored by git)
```

---

## Quickstart Guide

### Prerequisites
* Python 3.10 or newer
* pip

### Installation Steps

1. Clone the repository
   ```bash
   git clone https://github.com/mohanezhil525-pixel/ai-resume-analyzer.git
   cd ai-resume-analyzer
   ```

2. Create a virtual environment and install packages
   ```bash
   python -m venv .venv
   .venv\Scripts\activate
   python -m pip install -r requirements.txt
   ```
   On macOS or Linux, use `source .venv/bin/activate` instead.

3. Start the application
   ```bash
   python app.py
   ```

4. Access the application
   * Web app: `http://127.0.0.1:5000`
   * Printable report: `http://127.0.0.1:5000/report/<analysis-id>`

### Test with the samples
1. Open `http://127.0.0.1:5000`.
2. Upload `samples/sample_resume.pdf` or `samples/sample_resume.docx`.
3. Click **Load sample JD** to fill the job description.
4. Click **Analyze my resume** to see the score, missing skills, and suggestions.

### Resetting the Database
The SQLite database is created automatically on first start. To wipe all saved history and start fresh:
```bash
rm database/resume_analyzer.db
```

---

## Scoring Rules

| Area | Points | Rules |
| --- | --- | --- |
| Skills | 25 | 18 for technical skills (full marks at 10+), 7 for soft skills (full marks at 4+) |
| Education | 15 | 8 for a degree, 4 for field or result, 2 for institution, 1 for year or coursework |
| Projects | 20 | 10 for depth, 5 for results and action verbs, 3 for tools, 2 for a link |
| Experience | 20 | 10 for a role with title, organisation, and dates; 4 for 1+ year or 2+ roles; 3 for action verbs; 3 for measurable results |
| Formatting | 20 | 6 for contact details, 5 for headings, 4 for 250–900 words, 3 for bullets, 2 for date ranges |

---

## Deployment

The app is deployed on Render as a free web service.

* Build command: `pip install -r requirements.txt`
* Start command: `gunicorn app:app --bind 0.0.0.0:$PORT --workers 1 --threads 4 --timeout 60`
* Environment variables: `SECRET_KEY` (generated), `PYTHON_VERSION` = `3.12.7`

Notes about the free plan:
* The app sleeps after 15 minutes without visits. The first visit takes about one minute to wake it.
* The disk is temporary. Saved history resets when Render restarts or redeploys the app.
* History is private per browser with a signed cookie token. There is no user login.
