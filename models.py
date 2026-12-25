"""
SQLAlchemy database models for ResumeRank.

Tables:
- User: Registered user accounts with secure Werkzeug password hashing.
- Resume: Uploaded PDF resumes and their extracted text / detected sections.
- JobDescription: Optional job descriptions pasted for comparison.
- ResumeAnalysis: Structured analysis results (scores, skills, JD match,
  skills gap, and improvement suggestions) linked to a Resume and User.
"""

import json
from datetime import datetime, timezone

from flask_login import UserMixin
from flask_sqlalchemy import SQLAlchemy
from werkzeug.security import check_password_hash, generate_password_hash

db = SQLAlchemy()


def utc_now():
    """Return current UTC datetime (timezone-aware)."""
    return datetime.now(timezone.utc)


class User(UserMixin, db.Model):
    """Registered user account."""

    __tablename__ = "users"

    id = db.Column(db.Integer, primary_key=True)
    full_name = db.Column(db.String(120), nullable=False)
    email = db.Column(db.String(180), unique=True, nullable=False, index=True)
    password_hash = db.Column(db.String(256), nullable=False)
    target_role = db.Column(db.String(120), default="")
    experience_level = db.Column(db.String(50), default="Entry-Level")
    preferred_ai_mode = db.Column(db.String(30), default="auto")  # auto | local
    created_at = db.Column(db.DateTime, default=utc_now, nullable=False)

    resumes = db.relationship(
        "Resume", backref="owner", lazy=True, cascade="all, delete-orphan"
    )
    job_descriptions = db.relationship(
        "JobDescription", backref="owner", lazy=True, cascade="all, delete-orphan"
    )
    analyses = db.relationship(
        "ResumeAnalysis", backref="owner", lazy=True, cascade="all, delete-orphan"
    )

    def set_password(self, password: str) -> None:
        """Hash and store a plaintext password securely."""
        self.password_hash = generate_password_hash(password)

    def check_password(self, password: str) -> bool:
        """Verify a plaintext password against the stored hash."""
        return check_password_hash(self.password_hash, password)

    @property
    def initials(self) -> str:
        """Return up to two uppercase initials for avatar display."""
        parts = [p for p in self.full_name.strip().split() if p]
        if not parts:
            return "U"
        if len(parts) == 1:
            return parts[0][:2].upper()
        return (parts[0][0] + parts[-1][0]).upper()


class Resume(db.Model):
    """Metadata and extracted content for an uploaded PDF resume."""

    __tablename__ = "resumes"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False, index=True)
    original_filename = db.Column(db.String(255), nullable=False)
    stored_filename = db.Column(db.String(255), nullable=False, unique=True)
    file_size = db.Column(db.Integer, default=0)
    page_count = db.Column(db.Integer, default=0)
    extracted_text = db.Column(db.Text, default="")
    sections_json = db.Column(db.Text, default="{}")
    is_scanned = db.Column(db.Boolean, default=False)
    uploaded_at = db.Column(db.DateTime, default=utc_now, nullable=False)

    analyses = db.relationship(
        "ResumeAnalysis", backref="resume", lazy=True, cascade="all, delete-orphan"
    )

    @property
    def sections(self) -> dict:
        """Parse and return detected resume sections as a dictionary."""
        try:
            return json.loads(self.sections_json or "{}")
        except (json.JSONDecodeError, TypeError):
            return {}

    @property
    def file_size_kb(self) -> float:
        """Return file size in kilobytes rounded to 1 decimal place."""
        return round((self.file_size or 0) / 1024, 1)


class JobDescription(db.Model):
    """Job description pasted by a user for matching against a resume."""

    __tablename__ = "job_descriptions"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False, index=True)
    title = db.Column(db.String(200), default="Target Role")
    company = db.Column(db.String(160), default="")
    raw_text = db.Column(db.Text, nullable=False)
    created_at = db.Column(db.DateTime, default=utc_now, nullable=False)

    analyses = db.relationship("ResumeAnalysis", backref="job_description", lazy=True)


class ResumeAnalysis(db.Model):
    """Complete structured analysis report for a resume (and optional JD)."""

    __tablename__ = "resume_analyses"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False, index=True)
    resume_id = db.Column(db.Integer, db.ForeignKey("resumes.id"), nullable=False, index=True)
    job_description_id = db.Column(
        db.Integer, db.ForeignKey("job_descriptions.id"), nullable=True
    )

    overall_score = db.Column(db.Integer, default=0)
    job_match_score = db.Column(db.Integer, nullable=True)
    analysis_source = db.Column(db.String(120), default="Local Heuristic Analyzer")

    # Full validated JSON payload containing skills, summaries, gap analysis,
    # JD matching details, and ethical before/after improvement examples.
    result_json = db.Column(db.Text, default="{}")
    created_at = db.Column(db.DateTime, default=utc_now, nullable=False, index=True)

    @property
    def result(self) -> dict:
        """Return the validated analysis result dictionary."""
        try:
            return json.loads(self.result_json or "{}")
        except (json.JSONDecodeError, TypeError):
            return {}

    @property
    def score_label(self) -> str:
        """Return a human-friendly tier label for the estimated score."""
        score = self.overall_score or 0
        if score >= 85:
            return "Strong"
        if score >= 70:
            return "Good"
        if score >= 55:
            return "Fair"
        return "Needs Work"

    @property
    def score_color(self) -> str:
        """Return Bootstrap-compatible color keyword for the score."""
        score = self.overall_score or 0
        if score >= 85:
            return "success"
        if score >= 70:
            return "primary"
        if score >= 55:
            return "warning"
        return "danger"
