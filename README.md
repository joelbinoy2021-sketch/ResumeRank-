# ResumeRank – AI Resume Analyzer

A modern, full-stack Flask web application that helps job seekers analyze resumes (`.pdf`, `.docx`, `.txt`), compare them against job descriptions, identify skill gaps, and improve their applications ethically.

## Features

- **Authentication & Security:** Flask-Login sessions, salted Werkzeug password hashing, Flask-WTF CSRF protection on all forms, security response headers, user-scoped data isolation, randomized upload filenames, and **Delete My Account & Data**.
- **Dashboard:** KPIs (total analyzed, average score, latest score, unique skills), Chart.js score progression chart, and recent history table.
- **Multi-Format Extraction & Vision OCR:** Supports `.pdf` (PyMuPDF / pdfplumber / pypdf), `.docx` (`python-docx`), and `.txt`. Detects scanned PDFs and automatically runs **Gemini Vision OCR** when `GEMINI_API_KEY` is configured.
- **AI Analysis (Gemini API + Local Fallback):** Structured, strictly validated JSON analysis with overall score, technical & soft skills, summaries, strengths, weaknesses, and missing sections.
- **Job Description Matching & Skills Gap Charts:** Match percentage, matching/missing skills, keyword overlap, Chart.js doughnut chart, and prioritized learning roadmap.
- **Ethical Resume Improvement Assistant:** Before-and-after examples using bracketed placeholders instead of inventing fake metrics or qualifications.
- **History, Version Comparison & PDF Export:** Save analyses in SQLite (or PostgreSQL on Render), compare two versions side-by-side, delete old entries, and download ReportLab PDF reports.

## Run Locally

```bash
cd ResumeRank
python -m pip install -r requirements.txt
copy .env.example .env   # Optional: add your GEMINI_API_KEY
python app.py
```

Open `http://127.0.0.1:5000` in your browser.

## Deploy on GitHub + Render

1. **Push to GitHub** (`.gitignore` already excludes `.env`, `*.db`, and `uploads/*`):
   ```bash
   git init
   git add .
   git commit -m "Initial commit: ResumeRank"
   git branch -M main
   git remote add origin https://github.com/<your-username>/ResumeRank.git
   git push -u origin main
   ```
2. **Deploy on Render:**
   - Sign in to [render.com](https://render.com) → **New +** → **Blueprint** (or **Web Service**) → select your `ResumeRank` repo.
   - Render automatically detects `render.yaml` and `Procfile` (health check `/health`, Gunicorn server, auto-generated `SECRET_KEY`).
   - *(Optional)* Add `GEMINI_API_KEY` in Render's **Environment** tab to enable live Gemini AI & Vision OCR.
   - *(Optional)* For persistent production data across redeploys, attach a Render PostgreSQL database and set `DATABASE_URL` (also install `psycopg2-binary`).

## Running Automated Tests

```bash
python -m unittest discover -s tests -v
```
