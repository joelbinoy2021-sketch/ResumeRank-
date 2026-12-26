<div align="center">

# ResumeRank — AI Resume Analyzer

**Make Your Resume Job-Ready.**

A modern, full-stack Flask web application that analyzes resumes, compares them with target job descriptions, surfaces honest skill gaps, and delivers ethical, actionable improvements in a frosted glassmorphism dashboard.

[![Live Demo](https://img.shields.io/badge/Live%20Demo-ResumeRank-2563EB?style=for-the-badge&logo=render&logoColor=white)](https://resumerank-i4up.onrender.com/)

[![Python](https://img.shields.io/badge/Python-3.11%2B-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![Flask](https://img.shields.io/badge/Flask-3.1-000000?logo=flask&logoColor=white)](https://flask.palletsprojects.com/)
[![Bootstrap](https://img.shields.io/badge/Bootstrap-5.3-7952B3?logo=bootstrap&logoColor=white)](https://getbootstrap.com/)
[![Chart.js](https://img.shields.io/badge/Chart.js-4.4-FF6384?logo=chartdotjs&logoColor=white)](https://www.chartjs.org/)
[![Deploy to Render](https://img.shields.io/badge/Deploy-Render-46E3B7?logo=render&logoColor=000)](https://render.com/)

**[Try ResumeRank Live → https://resumerank-i4up.onrender.com/](https://resumerank-i4up.onrender.com/)**

> *Note: Hosted on Render's free tier — the first visit after inactivity may take ~30–50 seconds to wake up.*

</div>

---

## Key Features

- **Multi-Format Resume Parsing** — Upload `.pdf`, `.docx`, or `.txt` resumes with automatic text extraction and detection of 7 core sections (*Contact Information, Professional Summary, Education, Technical Skills, Work Experience, Projects, Certifications*).
- **Smart Scanned PDF Detection & Vision OCR** — Gracefully detects image-only PDFs instead of pretending extraction succeeded, and automatically runs **Gemini Vision OCR** when `GEMINI_API_KEY` is configured.
- **Structured AI Analysis (with Offline Fallback)** — Uses the **Gemini API** with strict JSON schema validation to generate an estimated score (`/100`), technical & soft skills, section summaries, strengths, weaknesses, and missing sections. Works instantly out of the box with a built-in Local Heuristic Analyzer even without an API key.
- **Job Description Matching & Skills Gap Charts** — Paste any job posting to see match overlap, matching vs. missing skills, keyword hits, a **Chart.js** doughnut chart, and a prioritized learning roadmap.
- **Ethical Resume Improvement Assistant** — Provides before-and-after phrasing examples using bracketed placeholders (`[insert real metric]`) — never inventing fake qualifications, certifications, or achievements.
- **Analytics Dashboard & History** — Tracks total resumes analyzed, average score, latest score, unique skills, and score trends over time.
- **Side-by-Side Version Comparison** — Compare any two saved analyses to measure score deltas and skill changes.
- **Downloadable PDF Reports** — Export clean, formatted reports powered by **ReportLab**.
- **Royal Indigo & Periwinkle Glass UI** — Cursor-responsive ambient glow, frosted Apple-style glassmorphism cards, subtle 3D tilt, responsive mobile sidebar, and workspace-safe back/forward navigation.

---

## Security & Ethical Principles

- **Password Security:** Salted hashing via `Werkzeug`.
- **CSRF Protection:** `Flask-WTF` tokens on every POST form.
- **Upload Safety:** Extension allowlist (`.pdf`, `.docx`, `.txt`), `%PDF` magic-byte verification, file size cap, and randomized UUID storage filenames.
- **Strict Data Isolation:** Every user can only access, download, or delete their own resumes and reports.
- **Account Deletion:** Users can permanently delete their account, uploaded files, and analysis history from **Settings**.
- **HTTP Security Headers:** `X-Content-Type-Options`, `X-Frame-Options`, and `Referrer-Policy`.
- **Secrets Management:** API keys remain strictly server-side via `.env` (excluded by `.gitignore`).
- **Transparent Scoring:** Scores are framed as helpful estimates, and keyword similarity is clearly distinguished from true job suitability.

---

## Tech Stack

| Layer | Technologies |
| :--- | :--- |
| **Backend** | Python, Flask (App Factory + Blueprints), Gunicorn |
| **Database** | SQLite (local) / PostgreSQL (production) with Flask-SQLAlchemy |
| **Auth & Security** | Flask-Login, Flask-WTF (CSRF), Werkzeug password hashing |
| **Document Parsing** | PyMuPDF (`pymupdf`), `pdfplumber`, `pypdf`, `python-docx` |
| **AI Integration** | Gemini REST API + Vision OCR (with local heuristic fallback) |
| **PDF Generation** | ReportLab |
| **Frontend** | HTML5, Jinja2, CSS3 (Glassmorphism), JavaScript, Bootstrap 5.3, Chart.js 4.4 |

---

## Project Structure

```text
ResumeRank/
├── app.py                   # Flask app factory, extensions, security headers & /health
├── config.py                # Environment-driven dev & production config
├── models.py                # SQLAlchemy models (User, Resume, JobDescription, ResumeAnalysis)
├── requirements.txt         # Python dependencies
├── Procfile                 # Gunicorn process file for Render / PaaS
├── render.yaml              # Render Blueprint configuration
├── .env.example             # Sample environment variables (never commit .env)
├── .gitignore
├── routes/
│   ├── auth.py              # Register, login, logout, profile, settings, delete account
│   ├── dashboard.py         # KPIs, trend chart & recent analyses
│   ├── resume.py            # Secure PDF/DOCX/TXT upload & text review
│   └── analysis.py          # AI run, JD match, history, compare & PDF export
├── services/
│   ├── pdf_extractor.py     # Multi-format parser, section detector & Gemini Vision OCR
│   ├── ai_analyzer.py       # Gemini API JSON analyzer + deterministic fallback
│   └── report_generator.py  # ReportLab downloadable PDF generator
├── templates/
│   ├── components/_logo.html
│   ├── base.html
│   ├── index.html           # Landing page
│   ├── login.html / register.html
│   ├── dashboard.html
│   ├── upload.html
│   ├── results.html
│   ├── history.html
│   ├── compare.html
│   ├── profile.html
│   └── settings.html
├── static/
│   ├── css/style.css        # Royal Indigo & Periwinkle Glass design system
│   └── js/main.js           # Cursor glow, tilt, dropzone & workspace navigation
├── uploads/                 # Local uploads (git-ignored)
└── tests/
    └── test_app.py          # End-to-end unittest suite
```

---

## Quick Start (Local)

```bash
# 1. Clone the repository
git clone https://github.com/<YOUR_USERNAME>/ResumeRank.git
cd ResumeRank

# 2. Install dependencies
python -m pip install -r requirements.txt

# 3. (Optional) Configure Gemini AI
copy .env.example .env      # On macOS/Linux: cp .env.example .env
# Add your GEMINI_API_KEY inside .env (optional — works offline without it)

# 4. Run the application
python app.py
```

Open **`http://127.0.0.1:5000`** in your browser.

---

## Deploy on Render

1. Push this repository to **GitHub**.
2. Sign in to [Render](https://render.com) → **New +** → **Blueprint**.
3. Select your **`ResumeRank`** repository — Render automatically detects `render.yaml` and `Procfile`.
4. Click **Apply** to deploy with Gunicorn, automatic `SECRET_KEY`, and `/health` monitoring.
5. *(Optional)* Add `GEMINI_API_KEY` in the **Environment** tab for live Gemini AI analysis and scanned PDF Vision OCR.
6. *(Optional)* Attach a Render PostgreSQL database and set `DATABASE_URL` (plus add `psycopg2-binary` to `requirements.txt`) for persistent production storage.

---

## Environment Variables

| Variable | Required | Description |
| :--- | :---: | :--- |
| `SECRET_KEY` | Prod | Flask session & CSRF signing key (auto-generated on Render) |
| `DATABASE_URL` | No | Defaults to local SQLite (`resumerank.db`); supports PostgreSQL |
| `GEMINI_API_KEY` | No | Enables live Gemini AI analysis & scanned PDF Vision OCR |
| `GEMINI_MODEL` | No | Defaults to `gemini-2.0-flash` |
| `MAX_CONTENT_LENGTH_MB` | No | Maximum upload size in MB (default: `10`) |
| `FLASK_ENV` | No | Set to `production` to enable secure HTTPS session cookies |

---

## Running Tests

```bash
python -m unittest discover -s tests -v
```

Covers authentication, password hashing, `.pdf`/`.docx`/`.txt` extraction, scanned PDF OCR detection, invalid upload rejection, JD matching, skills gap generation, version comparison, PDF report export, cross-user isolation, `/health`, security headers, and account deletion.

---

## Disclaimer

ResumeRank scores and match percentages are **automated estimates** designed to help you refine your resume honestly. They are not guarantees of recruitment or hiring outcomes, and keyword similarity is not identical to true job suitability.
