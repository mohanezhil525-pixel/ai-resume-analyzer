# AI Resume Analyzer

> ### 🚀 **Live app: [https://ai-resume-analyzer-vtdd.onrender.com](https://ai-resume-analyzer-vtdd.onrender.com)**
>
> **Try it now — upload a resume and get a score out of 100 in seconds.**

A Flask web app that reads a PDF or DOCX resume, extracts its text, and gives rule-based feedback. Users get a 100-point score, a breakdown of where every point came from, detected skills, missing skills for a pasted job description, improvement suggestions, saved history, and a downloadable PDF report.

The score is a transparent checklist. It does **not** predict hiring decisions.

## Features

- Drag-and-drop upload for PDF and DOCX resumes (up to 8 MB).
- Text extraction with PyPDF2 and python-docx, plus a preview of the extracted text.
- Rule-based analysis of skills, soft skills, education, experience, projects, certifications, and formatting.
- Resume score out of 100: Skills 25, Education 15, Projects 20, Experience 20, Formatting and readability 20.
- Job description matching with matched skills, missing skills, and a compatibility percentage. NLTK Porter stemming is used for the keyword fallback.
- Prioritised improvement suggestions.
- Dashboard with score ring, progress bars, skill chips, formatting checks, and job match details.
- SQLite history for multiple resumes, with delete and clear-all controls.
- Pandas summary of saved history (count, average score, best score, average job match).
- Printable HTML report page (`/report/<id>`) with Print / Save as PDF, plus a downloadable PDF report built with ReportLab.
- Clear error messages for unsupported, empty, damaged, password-protected, or image-only files.

## Project structure

```
resume-analyzer/
├── app.py                     # Flask routes and API
├── requirements.txt
├── README.md
├── analyzer/
│   ├── __init__.py
│   ├── resume_parser.py       # PDF/DOCX text extraction
│   ├── skill_extractor.py     # Transparent skill dictionary and matcher
│   ├── resume_scorer.py       # Scoring rules and suggestions
│   ├── job_matcher.py         # Job description comparison
│   └── pdf_report.py          # PDF report builder
├── database/
│   ├── __init__.py
│   └── database.py            # SQLite storage and Pandas summary
├── templates/
│   ├── index.html             # Upload page
│   └── dashboard.html         # Results, history, and report download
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

The SQLite database is created automatically at `database/resume_analyzer.db` on first start.

## Requirements

- Python 3.10 or newer
- pip
- The Python packages in `requirements.txt`:
  - Flask
  - PyPDF2
  - python-docx
  - NLTK
  - pandas
  - reportlab

NLTK and Pandas are imported directly. No extra NLTK data download is needed because only the built-in Porter stemmer is used.

## Installation

Run these commands from the project folder.

### Windows (PowerShell or Command Prompt)

```bash
python -m venv .venv
.venv\Scripts\activate
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
```

### macOS or Linux

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
```

## Run locally

```bash
python app.py
```

Open <http://127.0.0.1:5000> in a browser.

Optional environment variables:

| Variable | Default | Purpose |
| --- | --- | --- |
| `PORT` | `5000` | Port for the local server |
| `FLASK_DEBUG` | `0` | Set to `1` to enable Flask debug mode |
| `RESUME_ANALYZER_DB` | `database/resume_analyzer.db` | Alternative SQLite file path |

## Deploy online (Render, free)

The project is ready for [Render](https://render.com) with `render.yaml`, `Procfile`, `gunicorn`, and `.python-version`.

1. Create a new empty repository at <https://github.com/new> (for example `ai-resume-analyzer`). Do not add a README, `.gitignore`, or licence.
2. In the project folder, connect this folder to that repository and push:

   ```bash
   git init
   git add .
   git commit -m "AI Resume Analyzer"
   git branch -M main
   git remote add origin https://github.com/<your-username>/ai-resume-analyzer.git
   git push -u origin main
   ```

3. Sign in at <https://dashboard.render.com/register> with GitHub.
4. Click **New → Blueprint**, pick the repository, and click **Apply**. Render reads `render.yaml` and starts the free web service.
5. Wait for the deploy to finish, then copy the public link, for example `https://ai-resume-analyzer-xxxx.onrender.com`. Put that link on your resume.

If you prefer a manual Web Service instead of a Blueprint:

- **Runtime:** Python
- **Build command:** `pip install -r requirements.txt`
- **Start command:** `gunicorn app:app --bind 0.0.0.0:$PORT --workers 1 --threads 4 --timeout 60`
- **Environment variable:** `SECRET_KEY` (click **Generate**), `PYTHON_VERSION` = `3.12.7`
- **Instance type:** Free

Things to know about the free Render plan:

- The app sleeps after 15 minutes without visits. The first visit after that takes about one minute to wake it.
- The disk is temporary. Saved history and uploads reset when Render restarts or redeploys the app. This is fine for a demo; add a paid disk or a hosted database to keep history.
- History is private per browser. The app sets a signed cookie with a random browser token, and each browser only sees its own analyses. The report link only works in the browser that created it.

## How to test with the samples

1. Start the app and open <http://127.0.0.1:5000>.
2. Drop `samples/sample_resume.pdf` (or `samples/sample_resume.docx`) on the upload area.
3. Click **Load sample JD** to fill the job description, or paste `samples/sample_job_description.txt`.
4. Click **Analyze my resume**. The dashboard opens with the score, skills, job match, and suggestions.
5. Use **Download PDF report** to save the analysis.
6. Click **Analyze another resume** and upload the other sample file to add a second history entry.

The sample resume is for an early-career data analyst. With the sample job description it should show a strong score and a few missing skills (for example Tableau, Data Modeling, and AWS) to demonstrate the gap analysis.

To rebuild the sample files:

```bash
python scripts/generate_samples.py
```

## Scoring rules

| Area | Points | Rules |
| --- | --- | --- |
| Skills | 25 | 18 for technical skills (full marks at 10+), 7 for soft skills (full marks at 4+) |
| Education | 15 | 8 for a degree/diploma, 4 for field or academic result, 2 for institution, 1 for graduation year or coursework |
| Projects | 20 | 10 for depth (1 project = 5, 2 = 8, 3+ = 10), 5 for results plus action verbs, 3 for tools, 2 for a code/demo/profile link |
| Experience | 20 | 10 for a role with title/organisation/dates, 4 for 1+ year or 2+ roles, 3 for action verbs, 3 for measurable results |
| Formatting and readability | 20 | 6 for contact details, 5 for clear headings, 4 for 250–900 words, 3 for bullets, 2 for date ranges |

Job compatibility is the share of recognised skills in the job description that also appear in the resume. If no dictionary skills are found, the app falls back to important keywords with NLTK stemming. The dashboard shows which method was used.

## Error handling

- Unsupported extensions, files larger than 8 MB, and empty files are rejected before analysis.
- File signatures are checked so a renamed file cannot pass as a PDF or DOCX.
- Damaged PDFs/DOCX files and password-protected PDFs return a clear message.
- Files with too little selectable text (for example, image-only scans) are rejected.
- Missing or invalid job descriptions return a 400 error and the form shows the message.
- Unknown analysis IDs return 404; deleted analyses are removed from disk and the database.

## Notes and limits

- Analysis uses only the text extracted from the file. Images, colours, fonts, columns, and graphics are not checked.
- PDF text extraction depends on how the PDF was created. A text-based PDF works best.
- The skill dictionary is a fixed list in `analyzer/skill_extractor.py`. Skills outside that list are not counted.
- Uploaded files are stored in `uploads/` and text is stored in the local SQLite database. History is separated per browser with a signed cookie token, but there is no user login. On a public host, anyone can upload a file and get a private history for their own browser.
